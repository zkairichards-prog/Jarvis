import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { inspectSelfEdit, prepareSelfEdit, rollbackSelfEdit, runSelfEditChecks } from '../selfedit.mjs';
import { createTools } from '../tools.mjs';

const home = fs.mkdtempSync(path.join(os.tmpdir(), 'jarvis-selfedit-'));
const source = path.join(home, 'src');
const dataRoot = path.join(home, 'Roamies', 'Data', 'Improvements');
fs.mkdirSync(source, { recursive: true });
const git = (...args) => execFileSync('git', ['-C', source, ...args], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] });
git('init', '-q'); git('config', 'user.email', 'test@example.invalid'); git('config', 'user.name', 'JARVIS test');
fs.writeFileSync(path.join(source, 'app.mjs'), 'export const value = 1;\n');
const sidecar = path.join(source, 'showcase', 'tauri', 'sidecar');
fs.mkdirSync(sidecar, { recursive: true });
fs.writeFileSync(path.join(sidecar, 'package.json'), '{"scripts":{"test":"node test.js","build":"node build.js"}}\n');
git('add', 'app.mjs', 'showcase'); git('commit', '-qm', 'baseline');

const selfEdit = prepareSelfEdit({ repoPath: source, task: 'Improve the test feature.', home, dataRoot, id: 'test-branch' });
{
  const made = createTools({ allowActions: () => true, ui: () => {}, ask: async () => false, openUrl: async () => {}, onCommitments: () => {}, showList: () => {}, fmtWhen: String, commitmentsText: () => '', userName: 'Test', workdir: selfEdit.repo, own: selfEdit.repo, scopeRoot: selfEdit.repo });
  const tool = (name) => made.tools.find((x) => x.name === name);
  assert.equal((await tool('read_file').execute({ path: 'app.mjs' })).replace(/\r\n/g, '\n'), 'export const value = 1;\n');
  await assert.rejects(tool('read_file').execute({ path: source + '/app.mjs' }), /outside this development workspace/);
  await assert.rejects(tool('write_file').execute({ path: source + '/new.mjs', content: 'bad' }), /outside this development workspace/);
}
fs.writeFileSync(path.join(selfEdit.repo, 'app.mjs'), 'export const value = 2;\n');
fs.writeFileSync(path.join(selfEdit.repo, 'new-feature.test.mjs'), 'assert.equal(2, 2);\n');
const review = inspectSelfEdit(selfEdit.manifestPath, home);
assert.equal(review.diffCheck, 'passed');
assert.deepEqual(review.files.sort(), ['app.mjs', 'new-feature.test.mjs']);
assert.match(fs.readFileSync(review.patchPath, 'utf8'), /new-feature\.test\.mjs/);
assert.match(fs.readFileSync(review.patchPath, 'utf8'), /export const value = 2/);
const worktreeStatus = execFileSync('git', ['-C', selfEdit.repo, 'status', '--porcelain'], { encoding: 'utf8' });
assert.equal((worktreeStatus.match(/\?\?/g) ?? []).length, 1, 'review removes only its intent-to-add index marker');

let confirmation = 0;
await assert.rejects(runSelfEditChecks(selfEdit.manifestPath, { home, ask: async () => { confirmation++; return null; } }), /Checks were not run/);
assert.equal(confirmation, 1, 'test scripts require a live, explicit approval');
assert.equal(JSON.parse(fs.readFileSync(selfEdit.manifestPath, 'utf8')).tests, null);

const dirty = path.join(source, 'local-change.txt');
fs.writeFileSync(dirty, 'keep me');
assert.throws(() => prepareSelfEdit({ repoPath: source, task: 'another change', home, dataRoot, id: 'dirty' }), /Commit or save the existing changes/);
fs.rmSync(dirty);

assert.deepEqual(rollbackSelfEdit(selfEdit.manifestPath, home), { id: 'test-branch', status: 'rolled-back', branch: selfEdit.branch });
assert.ok(!fs.existsSync(selfEdit.repo));
assert.match(git('branch', '--list', selfEdit.branch), /^\s*$/);
fs.rmSync(home, { recursive: true, force: true });
console.log('self-edit worktree tests: passed');
