// Safe code-improvement workspaces. Edits are made in a Git worktree on a new branch, never in the live install.
// Test commands execute project scripts with the user's account permissions, so callers must ask for live approval.
import { randomUUID } from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFile, execFileSync } from 'node:child_process';
import { checkRead } from './safety.mjs';

const inside = (root, p) => { const r = path.relative(root, p); return r === '' || (!r.startsWith(`..${path.sep}`) && r !== '..' && !path.isAbsolute(r)); };
const privateFile = (file, body) => fs.writeFileSync(file, body, { mode: 0o600 });
function realPathForNewPath(file) {
  let ancestor = path.resolve(file);
  const suffix = [];
  while (!fs.existsSync(ancestor)) {
    const parent = path.dirname(ancestor);
    if (parent === ancestor) throw new Error('Could not resolve the self-edit workspace path.');
    suffix.unshift(path.basename(ancestor));
    ancestor = parent;
  }
  return path.resolve(fs.realpathSync.native(ancestor), ...suffix);
}
function git(root, args, { maxBuffer = 1 << 20 } = {}) {
  try { return execFileSync('git', ['-C', root, '-c', 'diff.external=', ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true, timeout: 20_000, maxBuffer }); }
  catch (e) { throw new Error(String(e.stderr || e.message || 'Git command failed').trim().slice(0, 500)); }
}
function readManifest(file, home = os.homedir()) {
  const manifest = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!manifest?.id || !manifest?.repo || !manifest?.source || !manifest?.branch || !manifest?.base) throw new Error('This self-edit record is incomplete.');
  const homeReal = fs.realpathSync.native(home), workspaceRoot = fs.realpathSync.native(path.dirname(file));
  const sourceReal = fs.realpathSync.native(manifest.source), repoReal = fs.realpathSync.native(manifest.repo);
  if (!inside(homeReal, sourceReal) || sourceReal === homeReal || !inside(workspaceRoot, repoReal) || repoReal !== fs.realpathSync.native(path.join(workspaceRoot, 'repo'))) throw new Error('Self-edit paths failed the workspace containment check.');
  const sourceTop = path.resolve(git(sourceReal, ['rev-parse', '--show-toplevel']).trim());
  const repoTop = path.resolve(git(repoReal, ['rev-parse', '--show-toplevel']).trim());
  if (!inside(sourceReal, sourceTop) || !inside(sourceTop, sourceReal) || !inside(repoReal, repoTop) || !inside(repoTop, repoReal)) throw new Error('A self-edit Git worktree no longer matches its record.');
  if (git(repoReal, ['branch', '--show-current']).trim() !== manifest.branch) throw new Error('The self-edit branch changed; refusing to use its record.');
  return manifest;
}

export function prepareSelfEdit({ repoPath, task, home, dataRoot = path.join(home, 'Roamies', 'Data', 'Improvements'), id = randomUUID() } = {}) {
  const request = String(task ?? '').trim();
  if (!request || request.length > 8000) throw new Error('Describe the code change in 1–8,000 characters.');
  const homeReal = fs.realpathSync.native(home);
  const given = String(repoPath ?? '').replace(/^~(?=$|[\\/])/, home);
  const input = fs.realpathSync.native(path.resolve(given));
  if (!inside(homeReal, input) || input === homeReal) throw new Error('Choose a Git source checkout inside your user folder.');
  const source = fs.realpathSync.native(git(input, ['rev-parse', '--show-toplevel']).trim());
  if (!inside(homeReal, source) || source === homeReal) throw new Error('The Git repository must be inside your user folder.');
  if (git(source, ['status', '--porcelain=v1', '--untracked-files=all']).trim()) throw new Error('Commit or save the existing changes in that checkout before starting. Self-edit starts from its latest commit.');
  const base = git(source, ['rev-parse', 'HEAD']).trim();
  const targetRoot = path.resolve(dataRoot, id);
  const targetRootReal = realPathForNewPath(targetRoot);
  if (!inside(homeReal, targetRootReal) || fs.existsSync(targetRoot)) throw new Error('The self-edit workspace path is unsafe or already exists.');
  const repo = path.join(targetRoot, 'repo');
  const manifestPath = path.join(targetRoot, 'manifest.json');
  const branch = `jarvis/self-edit-${id.replace(/[^a-z0-9-]/gi, '').slice(0, 40)}`;
  fs.mkdirSync(targetRoot, { recursive: true, mode: 0o700 });
  try {
    git(source, ['worktree', 'add', '-b', branch, repo, base]);
    const manifest = { id, task: request, source, repo, branch, base, createdAt: new Date().toISOString(), status: 'editing', tests: null };
    privateFile(manifestPath, JSON.stringify(manifest, null, 2));
    return { ...manifest, manifestPath, reviewPath: path.join(targetRoot, 'review.patch') };
  } catch (error) {
    try { git(source, ['worktree', 'remove', '--force', repo]); } catch {}
    try { git(source, ['branch', '-D', branch]); } catch {}
    fs.rmSync(targetRoot, { recursive: true, force: true });
    throw error;
  }
}

export function inspectSelfEdit(manifestPath, home = os.homedir()) {
  const m = readManifest(manifestPath, home);
  const status = git(m.repo, ['status', '--porcelain=v1', '-z', '--untracked-files=all']);
  const entries = status.split('\0').filter(Boolean).slice(0, 200);
  const files = entries.map((line) => line.slice(3)).filter(Boolean);
  if (files.length !== entries.length) throw new Error('Could not safely list all changed paths for review.');
  for (const file of files) {
    const result = checkRead(path.join(m.repo, file), home);
    if (result.level === 'block') throw new Error(`A changed path is protected by the file safety rules and is excluded from self-edit review: ${file}`);
  }
  const untracked = entries.filter((line) => line.startsWith('??')).map((line) => line.slice(3));
  if (untracked.length) git(m.repo, ['add', '--intent-to-add', '--', ...untracked]);
  let diffCheck, stat, patch;
  try {
    diffCheck = git(m.repo, ['--no-pager', 'diff', '--check', 'HEAD', '--', ...files], { maxBuffer: 2 << 20 }).trim();
    stat = git(m.repo, ['--no-pager', 'diff', '--stat', 'HEAD', '--', ...files], { maxBuffer: 2 << 20 }).trim();
    // The patch is a review copy, never applied by the app; no external diff driver is allowed.
    patch = git(m.repo, ['--no-pager', 'diff', '--no-ext-diff', '--binary', 'HEAD', '--', ...files], { maxBuffer: 2 << 20 });
  } finally { if (untracked.length) git(m.repo, ['reset', '--quiet', '--', ...untracked]); }
  if (patch.length > 2 << 20) throw new Error('The code diff is over 2 MB. Review it in the worktree before continuing.');
  const patchPath = path.join(path.dirname(manifestPath), 'review.patch');
  privateFile(patchPath, patch);
  m.status = 'review';
  m.reviewedAt = new Date().toISOString();
  privateFile(manifestPath, JSON.stringify(m, null, 2));
  return { id: m.id, task: m.task, branch: m.branch, source: m.source, worktree: m.repo, base: m.base, files, diffStat: stat || '(no tracked changes yet)', diffCheck: diffCheck || 'passed', patchPath, tests: m.tests };
}

export async function runSelfEditChecks(manifestPath, { ask, signal, home = os.homedir() } = {}) {
  const m = readManifest(manifestPath, home);
  const sidecar = path.join(m.repo, 'showcase', 'tauri', 'sidecar');
  if (!fs.existsSync(path.join(sidecar, 'package.json'))) throw new Error('No supported sidecar test suite was found in this checkout.');
  const answer = await ask({ placeholder: `Run project code from the self-edit worktree on this computer? This executes the checkout's npm test and npm run build scripts and their dependencies.`, always: true }, signal);
  if (!answer || answer === 'no') throw new Error('Checks were not run; the code was left in its separate worktree.');
  const command = process.platform === 'win32' ? 'npm.cmd' : 'npm';
  const results = [];
  for (const args of [['test'], ['run', 'build']]) {
    const label = `npm ${args.join(' ')}`;
    try {
      const { output, error } = await new Promise((resolve) => {
        execFile(command, args, { cwd: sidecar, encoding: 'utf8', windowsHide: true, timeout: 15 * 60_000, maxBuffer: 12 << 20, shell: process.platform === 'win32', signal }, (err, stdout, stderr) => {
          resolve({ error: err, output: `${stdout || ''}${stderr ? `\n[stderr]\n${stderr}` : ''}` });
        });
      });
      if (error) throw Object.assign(error, { captured: output });
      results.push({ command: label, ok: true, output: output.slice(-6000) });
    } catch (e) {
      results.push({ command: label, ok: false, output: String(e.captured || '') + (e.captured ? '' : String(e.stderr || e.message || '')).slice(-6000) });
      break;
    }
  }
  m.tests = { at: new Date().toISOString(), results, passed: results.length === 2 && results.every((r) => r.ok) };
  m.status = m.tests.passed ? 'tested' : 'test-failed';
  privateFile(manifestPath, JSON.stringify(m, null, 2));
  return m.tests;
}

export function rollbackSelfEdit(manifestPath, home = os.homedir()) {
  const m = readManifest(manifestPath, home);
  const repoReal = fs.realpathSync.native(m.repo);
  git(m.source, ['worktree', 'remove', '--force', repoReal]);
  git(m.source, ['branch', '-D', m.branch]);
  m.status = 'rolled-back';
  privateFile(manifestPath, JSON.stringify(m, null, 2));
  return { id: m.id, status: m.status, branch: m.branch };
}
