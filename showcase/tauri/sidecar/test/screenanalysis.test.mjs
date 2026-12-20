import assert from 'node:assert/strict';
import { createScreenAnalyzer, SCREEN_ANALYSIS_MIN_INTERVAL_MS } from '../screenanalysis.mjs';

assert.equal(SCREEN_ANALYSIS_MIN_INTERVAL_MS, 30_000);
const flush = async () => { await Promise.resolve(); await new Promise((resolve) => setImmediate(resolve)); };

{
  let now = 100_000, enabled = true;
  const timers = [], checked = [], notices = [];
  const analyzer = createScreenAnalyzer({
    enabled: () => enabled,
    now: () => now,
    schedule: (fn, ms) => { const t = { fn, ms, cancelled: false }; timers.push(t); return t; },
    cancel: (t) => { t.cancelled = true; },
    analyze: async (s) => { checked.push(s); return 'NO_ALERT'; },
    onResult: (result, s) => notices.push([result, s]),
  });
  const snap = (text) => ({ app: 'Notepad', title: 'Notes', text, change: { added: [text], removedCount: 0 }, at: now });
  analyzer.observe(snap('first'));
  const initial = timers.shift();
  assert.equal(initial.ms, 0, 'the first change is analyzed immediately');
  initial.fn();
  await flush();
  assert.equal(checked.length, 1);
  analyzer.observe(snap('second'));
  const cooldown = timers.shift();
  assert.equal(cooldown.ms, SCREEN_ANALYSIS_MIN_INTERVAL_MS, 'subsequent analyses are rate-limited');
  analyzer.observe(snap('latest'));
  assert.equal(timers.length, 0, 'fast changes replace one pending snapshot rather than queueing history');
  now += cooldown.ms;
  cooldown.fn();
  await flush();
  assert.equal(checked.length, 2);
  assert.equal(checked[1].text, 'latest', 'only the most recent changed snapshot is analyzed');
  assert.equal(checked[1].change.added[0], 'latest', 'the latest change summary travels with its current snapshot');
  assert.equal(notices.length, 2);
  analyzer.pause();
  enabled = false;
}

{
  let enabled = true, signal;
  const timers = [];
  const analyzer = createScreenAnalyzer({
    enabled: () => enabled,
    now: () => 100_000,
    schedule: (fn) => { timers.push(fn); return fn; },
    cancel: () => {},
    analyze: (_s, s) => { signal = s; return new Promise(() => {}); },
  });
  analyzer.observe({ app: 'Browser', title: 'Page', text: 'visible', at: 1 });
  timers.shift()();
  await flush();
  assert.equal(signal.aborted, false);
  analyzer.pause();
  assert.equal(signal.aborted, true, 'pausing cancels an in-flight screen analysis');
}

console.log('screen analysis tests: throttling, latest-only queue and pause cancellation passed');
