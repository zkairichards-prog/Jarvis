import { interpretLayout } from './visual-layout.mjs';
import { screenMeaning } from './screen-semantics.mjs';
import { excludedWindow, safeScreenText, needsLocalOcr } from './screen-policy.mjs';
// Desktop awareness. It keeps only the latest active-window snapshot in RAM;
// it never writes screenshots or a screen history to disk.
export const SCREEN_WATCH_INTERVAL_MS = 3_000;
const SECRET_TEXT = /\b(?:password|passcode|one[- ]time code|verification code|api key|secret key|access token|bank account|account number|card number|security code|credit card)\b/i;
const PRIVATE_SURFACE = /lock screen|windows security|credential|password manager|sign[ -]?in|log[ -]?in|authentication|verification|bank|payment|wallet|cash app|credit card/i;
const scrub = (s) => String(s ?? '')
  .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, '[email]')
  .replace(/\b(?:\d[ -]?){12,19}\b/g, '[number]')
  .replace(/https?:\/\/\S+/gi, '[web page]')
  .replace(/\s+/g, ' ').trim();
const partsOf = (text) => String(text ?? '').split(' · ').map((s) => s.trim()).filter(Boolean);
function screenChange(previous, next) {
  const oldParts = new Set(partsOf(previous?.text));
  const newParts = partsOf(next.text);
  const newSet = new Set(newParts);
  const added = newParts.filter((s) => !oldParts.has(s)).slice(0, 12).map((s) => s.slice(0, 240));
  const removedCount = [...oldParts].filter((s) => !newSet.has(s)).length;
  return {
    appChanged: !!previous && previous.app !== next.app,
    titleChanged: !!previous && previous.title !== next.title,
    added,
    removedCount: Math.min(removedCount, 99),
  };
}

export function createScreenWatch({ enabled = () => false, readFront, readWindow, readOcr = null, ocrEnabled = () => false, ocrIntervalMs = () => 15000, onSample = () => {}, onChange = () => {}, exclusions = () => [], intervalMs = SCREEN_WATCH_INTERVAL_MS, now = Date.now } = {}) {
  let timer = null, busy = false, latest = null, stopped = false, frontKey = '', lastReadAt = 0, lastOcrAt = -Infinity;
  const snapshot = () => latest && ({ ...latest });
  async function tick() {
    if (stopped || busy || !enabled()) return;
    busy = true;
    const startedAt = performance.now();
    try {
      const front = await readFront();
      if (!front?.app) { frontKey = ''; if (latest) { latest = null; onChange(null); } return; }
      // Skip lock/auth flows. Read-only UI Automation does not expose password control values,
      // but these common secure surfaces should not be inspected at all.
      const appTitle = `${front.app} ${front.title ?? ''}`;
      if (PRIVATE_SURFACE.test(appTitle) || excludedWindow(front, exclusions())) {
        frontKey = '';
        const skipped = { at: now(), app: scrub(front.app), title: scrub(front.title), text: '', skipped: 'secure window' };
        if (latest?.skipped !== skipped.skipped || latest?.app !== skipped.app || latest?.title !== skipped.title) { latest = skipped; onChange(snapshot()); }
        return;
      }
      // A changed foreground window triggers an immediate read. Refresh text periodically
      // even in the same window to catch edits and page updates.
      const keyNow = JSON.stringify([front.app, front.title ?? '', front.url ?? '']);
      if (keyNow === frontKey && now() - lastReadAt < intervalMs) return;
      const ui = await readWindow();
      if (!enabled() || !ui || excludedWindow(ui.window ?? front, exclusions()) ||
          (ui.window?.id && front.id && ui.window.id !== front.id)) return;
      let ocrText = '', visual = null;
      if (ocrEnabled() && readOcr && now() - lastOcrAt >= Math.max(15000, ocrIntervalMs()) && needsLocalOcr({ text: (ui.texts ?? []).join(' '), controls: ui.controls ?? [] })) {
        lastOcrAt = now();
        const ocr = await readOcr(front).catch(() => null);
        if (ocr?.window?.id && ocr.window.id === front.id && !excludedWindow(ocr.window, exclusions()) && enabled() && ocrEnabled()) { visual = interpretLayout(ocr.lines ?? []); ocrText = visual.text || safeScreenText(ocr.text); }
      }
      frontKey = keyNow; lastReadAt = now();
      if (!enabled()) return;
      const labels = (ui?.controls ?? [])
        .filter((c) => !c.offscreen && !SECRET_TEXT.test(`${c.label ?? ''} ${c.role ?? ''}`))
        .map((c) => c.label)
        .filter(Boolean);
      const text = [...(ui?.texts ?? []), ...labels, ocrText]
        .map(safeScreenText).map(scrub).filter((s) => s.length > 1 && !SECRET_TEXT.test(s))
        .filter((s, i, a) => a.indexOf(s) === i).join(' · ').slice(0, 1800);
      const next = { at: now(), app: scrub(front.app), title: scrub(front.title), text, meaning: visual?.status !== 'unknown' && visual?.status ? visual.status : screenMeaning(text), region: visual?.region ?? null, source: ocrText ? 'local-ocr' : 'accessibility' };
      const key = (s) => JSON.stringify({ app: s?.app, title: s?.title, text: s?.text, skipped: s?.skipped });
      if (key(latest) !== key(next)) {
        const change = screenChange(latest, next);
        latest = next;
        onChange({ ...next, change });
      } else if (latest) latest = next;
      onSample(snapshot());
    } catch {
      // Permission issues or unsupported apps are transient; the next scheduled sample retries.
    } finally {
      busy = false;
      if (enabled() && !stopped) {
        // Keep starts near the requested cadence while never allowing concurrent UI Automation reads.
        timer = setTimeout(schedule, Math.max(0, intervalMs - (performance.now() - startedAt)));
        timer.unref?.();
      }
    }
  }
  function schedule() {
    if (stopped) return;
    clearTimeout(timer);
    if (!enabled()) { latest = null; frontKey = ''; lastReadAt = 0; lastOcrAt = -Infinity; onChange(null); return; }
    void tick();
  }
  function setEnabled() { schedule(); }
  function setIntervalMs(ms) {
    const value = Number(ms);
    if (!Number.isFinite(value) || value < 250) throw new RangeError('Screen watch interval must be at least 250 ms');
    intervalMs = value;
    frontKey = '';
    if (enabled()) schedule();
    return intervalMs;
  }
  function stop() { stopped = true; clearTimeout(timer); timer = null; latest = null; }
  if (enabled()) schedule();
  return { snapshot, setEnabled, setIntervalMs, intervalMs: () => intervalMs, stop };
}
