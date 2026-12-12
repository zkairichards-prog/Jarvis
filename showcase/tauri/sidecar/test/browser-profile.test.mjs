import assert from 'node:assert/strict';
import fsSync from 'node:fs';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { EventEmitter } from 'node:events';
import { launchProfileContext } from '../browser-profile.mjs';

const root = await fs.mkdtemp(path.join(os.tmpdir(), 'jarvis-browser-profile-'));
process.on('exit', () => fsSync.rmSync(root, { recursive: true, force: true }));
const profile = path.join(root, 'Profile');
const lock = path.join(profile, '.jarvis-profile-lock');
let launches = 0;
const waitForUnlock = async () => {
  for (let i = 0; i < 30; i++) {
    try { await fs.stat(lock); } catch (error) { if (error.code === 'ENOENT') return; throw error; }
    await new Promise((resolve) => setTimeout(resolve, 10));
  }
  assert.fail('profile lock was not released');
};
const fakeLaunch = async (_dir, headless) => {
  launches++;
  assert.equal(headless, true);
  const context = new EventEmitter();
  context.close = async () => context.emit('close');
  context.pages = () => [];
  context.newPage = async () => ({});
  return context;
};

const first = await launchProfileContext(profile, { launchContext: fakeLaunch });
assert.equal(launches, 1);
assert.ok(JSON.parse(await fs.readFile(lock, 'utf8')).token);
await assert.rejects(launchProfileContext(profile, { launchContext: fakeLaunch }), /already open/);
assert.equal(launches, 1, 'a second browser cannot use the same profile');
await first.close();
await waitForUnlock();

await assert.rejects(launchProfileContext(profile, { launchContext: async () => { throw new Error('launch failed'); } }), /launch failed/);
await waitForUnlock();

await fs.writeFile(lock, JSON.stringify({ pid: 2_147_483_647, token: 'stale' }));
const recovered = await launchProfileContext(profile, { launchContext: fakeLaunch });
assert.equal(launches, 2, 'a lock from an exited process is recovered');
await recovered.close();
console.log('Isolated browser profile lock checks passed.');
