// Opt-in, low-rate desktop awareness. It keeps only the latest active-window snapshot in RAM;
// it never writes screenshots or a screen history to disk.
const SECRET_TEXT = /\b(?:password|passcode|one[- ]time code|verification code|api key|secret key|access token|bank account|account number|card number|security code|credit card)\b/i;
const PRIVATE_SURFACE = /lock screen|windows security|credential|password manager|sign[ -]?in|log[ -]?in|authentication|verification|bank|payment|wallet|cash app|credit card/i;
const scrub = (s) => String(s ?? '')
  .replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, '[email]')
  .replace(/\b(?:\d[ -]?){12,19}\b/g, '[number]')
  .replace(/https?:\/\/\S+/gi, '[web page]')
  .replace(/\s+/g, ' ').trim();

export function createScreenWatch({ enabled = () => false, readFront, readWindow, onChange = () => {}, intervalMs = 12_000, now = Date.now } = {}) {
  let timer = null, busy = false, latest = null, stopped = false;
  const snapshot = () => latest && ({ ...latest });
  async function tick() {
    if (stopped || busy || !enabled()) return;
    busy = true;
    try {
      const front = await readFront();
      if (!front?.app) { latest = null; return; }
      // Skip lock/auth flows. Read-only UI Automation does not expose password control values,
      // but these common secure surfaces should not be inspected at all.
      const appTitle = `${front.app} ${front.title ?? ''}`;
      if (PRIVATE_SURFACE.test(appTitle)) {
        latest = { at: now(), app: scrub(front.app), title: scrub(front.title), text: '', skipped: 'secure window' };
        onChange(snapshot());
        return;
      }
      const ui = await readWindow();
      if (!enabled()) return;
      const labels = (ui?.controls ?? [])
        .filter((c) => !c.offscreen && !SECRET_TEXT.test(`${c.label ?? ''} ${c.role ?? ''}`))
        .map((c) => c.label)
        .filter(Boolean);
      const text = [...(ui?.texts ?? []), ...labels]
        .map(scrub).filter((s) => s.length > 1 && !SECRET_TEXT.test(s))
        .filter((s, i, a) => a.indexOf(s) === i).join(' · ').slice(0, 1800);
      const next = { at: now(), app: scrub(front.app), title: scrub(front.title), text };
      if (JSON.stringify({ ...latest, at: 0 }) !== JSON.stringify({ ...next, at: 0 })) {
        latest = next;
        onChange(snapshot());
      } else if (latest) latest = { ...latest, at: next.at };
    } catch {
      // Permission issues or unsupported apps are transient; the next scheduled sample retries.
    } finally { busy = false; }
  }
  function schedule() {
    if (stopped) return;
    clearTimeout(timer);
    if (!enabled()) { latest = null; onChange(null); return; }
    void tick().finally(() => {
      if (enabled() && !stopped) {
        timer = setTimeout(schedule, intervalMs);
        timer.unref?.();
      }
    });
  }
  function setEnabled() { schedule(); }
  function stop() { stopped = true; clearTimeout(timer); timer = null; latest = null; }
  if (enabled()) schedule();
  return { snapshot, setEnabled, stop };
}
