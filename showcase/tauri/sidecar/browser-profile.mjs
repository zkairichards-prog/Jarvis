import fs from 'node:fs/promises';
import path from 'node:path';
import { randomUUID } from 'node:crypto';
import { DATA_DIR } from './datadir.mjs';

export const backgroundBrowserProfile = () => path.join(DATA_DIR, 'BackgroundBrowser', 'Profile');

let signInContext = null;

async function browserContext(profileDir, headless) {
  const { chromium } = await import('playwright-core');
  const installs = [{ channel: 'msedge' }, { channel: 'chrome' }];
  if (process.platform === 'linux') {
    for (const exe of ['/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/google-chrome']) {
      try { if ((await import('node:fs')).existsSync(exe)) installs.push({ executablePath: exe }); } catch {}
    }
  }
  let last;
  for (const install of installs) {
    try {
      return await chromium.launchPersistentContext(profileDir, {
        ...install, headless, timeout: 8000, acceptDownloads: false, serviceWorkers: 'block',
        args: ['--disable-extensions', '--disable-background-networking'],
      });
    } catch (error) { last = error; }
  }
  throw new Error(`Couldn't start a separate JARVIS browser. Install Chrome or Edge and try again${last?.message ? ` (${last.message.slice(0, 140)})` : ''}.`);
}

function processExists(pid) {
  if (!Number.isInteger(pid) || pid < 2) return false;
  try { process.kill(pid, 0); return true; } catch (e) { return e.code === 'EPERM'; }
}

/** A single owner at a time avoids Chromium profile corruption across agents and the sign-in window. */
async function acquire(profileDir) {
  const lockPath = path.join(profileDir, '.jarvis-profile-lock');
  for (let tries = 0; tries < 2; tries++) {
    const token = randomUUID();
    try {
      const fd = await fs.open(lockPath, 'wx', 0o600);
      await fd.writeFile(JSON.stringify({ pid: process.pid, token }));
      await fd.close();
      return async () => {
        try {
          const owner = JSON.parse(await fs.readFile(lockPath, 'utf8'));
          if (owner.token === token) await fs.unlink(lockPath);
        } catch {}
      };
    } catch (e) {
      if (e.code !== 'EEXIST') throw e;
      let owner;
      try { owner = JSON.parse(await fs.readFile(lockPath, 'utf8')); } catch {}
      if (processExists(owner?.pid)) throw new Error('The JARVIS browser profile is already open. Close its sign-in window or wait for its background task to finish.');
      await fs.unlink(lockPath).catch(() => {});
    }
  }
  throw new Error('The JARVIS browser profile is busy. Try again in a moment.');
}

export async function launchProfileContext(profileDir = backgroundBrowserProfile(), { headless = true, launchContext = browserContext } = {}) {
  await fs.mkdir(profileDir, { recursive: true, mode: 0o700 });
  const release = await acquire(profileDir);
  try {
    const context = await launchContext(profileDir, headless);
    context.once('close', release);
    return context;
  } catch (error) { await release(); throw error; }
}

/** Opens a separate profile window so the user enters credentials directly on the site. */
export async function openBackgroundSignInBrowser(profileDir = backgroundBrowserProfile()) {
  if (signInContext) return signInContext;
  signInContext = await launchProfileContext(profileDir, { headless: false });
  signInContext.once('close', () => { signInContext = null; });
  if (!signInContext.pages().length) await signInContext.newPage();
  return signInContext;
}

export const isBackgroundSignInBrowserOpen = () => !!signInContext;

/** The user closes the sign-in window before background jobs use the same isolated profile. */
export async function closeBackgroundSignInBrowser() {
  if (!signInContext) return false;
  const current = signInContext;
  signInContext = null;
  await current.close().catch(() => {});
  return true;
}

