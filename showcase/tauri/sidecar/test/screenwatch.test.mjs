import assert from 'node:assert/strict';
import { createScreenWatch, SCREEN_WATCH_INTERVAL_MS } from '../screenwatch.mjs';

assert.equal(SCREEN_WATCH_INTERVAL_MS, 3_000, 'Windows screen awareness samples on a three-second cadence by default');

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
  assert.deepEqual(changed.change, { appChanged: false, titleChanged: false, added: ['Task list', 'Due today'], removedCount: 0 }, 'the first sample identifies current visible text as newly seen');
  assert.ok(!changed.text.includes('private value'), 'never forwards field values');
  on = false;
  watch.setEnabled();
  assert.equal(watch.snapshot(), null, 'pause clears the in-memory context');
  watch.stop();
}

{
  let title = 'Draft 1', visible = 'Step one', last;
  const watch = createScreenWatch({
    enabled: () => true,
    intervalMs: 60_000,
    readFront: async () => ({ app: 'Editor', title }),
    readWindow: async () => ({ texts: [visible] }),
    onChange: (s) => { if (s) last = s; },
  });
  await wait();
  title = 'Draft 2'; visible = 'Step two';
  watch.setIntervalMs(1_000);
  await wait();
  assert.equal(last.change.titleChanged, true, 'the screen change marks a window title transition');
  assert.deepEqual(last.change.added, ['Step two'], 'the change summary contains current new text');
  assert.equal(last.change.removedCount, 1, 'removed text is counted without retaining its content');
  assert.equal(watch.snapshot().change, undefined, 'the stored snapshot does not retain a text history');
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

{
  let on = true, reads = 0;
  const watch = createScreenWatch({
    enabled: () => on,
    intervalMs: 60_000,
    readFront: async () => ({ app: 'Notepad', title: 'Notes' }),
    readWindow: async () => { reads++; return { texts: ['Still open'] }; },
  });
  await wait();
  assert.equal(watch.intervalMs(), 60_000);
  assert.equal(watch.setIntervalMs(1_000), 1_000, 'supports on-demand one-second sampling');
  await wait();
  assert.equal(reads, 2, 'changing the interval triggers a fresh sample immediately');
  on = false;
  watch.setEnabled();
  watch.stop();
}

{
  let activeReads = 0, maxActiveReads = 0, samples = 0;
  const watch = createScreenWatch({
    enabled: () => true,
    intervalMs: 10,
    readFront: async () => {
      activeReads++;
      maxActiveReads = Math.max(maxActiveReads, activeReads);
      await wait(8);
      activeReads--;
      return { app: 'Notepad', title: 'Notes' };
    },
    readWindow: async () => { samples++; await wait(8); return { texts: ['Still open'] }; },
  });
  await wait(70);
  assert.ok(samples > 1, 'repeats sampling at the configured cadence');
  assert.equal(maxActiveReads, 1, 'never overlaps active-window reads');
  watch.stop();
}

console.log('screenwatch: three-second default, one-second mode, privacy skips and pause clearing passed');
