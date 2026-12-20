import { createHash } from 'node:crypto';

// Screen text can change quickly. Keep analysis calls bounded even in one-second watch mode.
export const SCREEN_ANALYSIS_MIN_INTERVAL_MS = 30_000;

const signatureOf = (s) => createHash('sha256')
  .update(`${s.app ?? ''}\n${s.title ?? ''}\n${s.text ?? ''}\n${JSON.stringify(s.change ?? null)}`)
  .digest('hex');

/** Sends only the latest changed, non-sensitive screen text to an analyzer. No screen history is kept. */
export function createScreenAnalyzer({
  enabled = () => false,
  analyze = async () => '',
  onResult = () => {},
  onError = () => {},
  intervalMs = SCREEN_ANALYSIS_MIN_INTERVAL_MS,
  now = Date.now,
  schedule = setTimeout,
  cancel = clearTimeout,
} = {}) {
  let timer = null, active = null, pending = null, busy = false, lastStarted = 0, lastSignature = '';

  function pause() {
    if (timer) cancel(timer);
    timer = null;
    pending = null;
    lastSignature = '';
    active?.abort();
  }

  function scheduleNext() {
    if (timer || busy || !pending || !enabled()) return;
    const wait = Math.max(0, intervalMs - (now() - lastStarted));
    timer = schedule(() => {
      timer = null;
      void run();
    }, wait);
    timer?.unref?.();
  }

  async function run() {
    if (!enabled() || !pending || busy) return;
    const snapshot = pending;
    pending = null;
    busy = true;
    lastStarted = now();
    const controller = new AbortController();
    active = controller;
    try {
      const result = await analyze(snapshot, controller.signal);
      if (enabled() && !controller.signal.aborted && result) onResult(result, snapshot);
    } catch (error) {
      if (!controller.signal.aborted) onError(error, snapshot);
    } finally {
      if (active === controller) active = null;
      busy = false;
      scheduleNext();
    }
  }

  function observe(snapshot) {
    if (!enabled() || !snapshot || snapshot.skipped || ['local-ocr', 'local-vision'].includes(snapshot.source) || !snapshot.text) {
      pause();
      return;
    }
    const signature = signatureOf(snapshot);
    if (signature === lastSignature) return;
    lastSignature = signature;
    // Replace the queued sample instead of accumulating a screen history.
    pending = { app: snapshot.app, title: snapshot.title, text: snapshot.text, change: snapshot.change ?? null, at: snapshot.at };
    scheduleNext();
  }

  return { observe, pause, busy: () => busy, lastStarted: () => lastStarted };
}
