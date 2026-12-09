import assert from 'node:assert/strict';
import { createScreenWatch } from '../screenwatch.mjs';

const wait = (ms = 20) => new Promise((resolve) => setTimeout(resolve, ms));

{
  let on = true, readCount = 0, changed;
  const watch = createScreenWatch({
    enabled: () => on,
    intervalMs: 60_000,
    readFront: async () => ({ app: 'Notepad', title: 'Notes' }),
    readWindow: async () => ({ texts: ['Task list'], controls: [{ label: 'Due today', value: 'private value' }] }),
    onChange: (s) => { if (s) { changed = s; readCount++; } },
  });
  await wait();
  assert.equal(readCount, 1, 'captures a live snapshot on opt-in');
  assert.equal(changed.app, 'Notepad');
  assert.match(changed.text, /Task list · Due today/);
  assert.ok(!changed.text.includes('private value'), 'never forwards field values');
  on = false;
  watch.setEnabled();
  assert.equal(watch.snapshot(), null, 'pause clears the in-memory context');
  watch.stop();
}

{
  let reads = 0, last;
  const watch = createScreenWatch({
    enabled: () => true,
    intervalMs: 60_000,
    readFront: async () => ({ app: 'Browser', title: 'Online Banking Sign in' }),
    readWindow: async () => { reads++; return {}; },
    onChange: (s) => { if (s) last = s; },
  });
  await wait();
  assert.equal(reads, 0, 'does not inspect credential, sign-in, or banking windows');
  assert.equal(last.skipped, 'secure window');
  watch.stop();
}

console.log('screenwatch: opt-in sampling, pause clearing and secure-window skip passed');
