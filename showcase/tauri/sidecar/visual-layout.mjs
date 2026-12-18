import { safeScreenText } from './screen-policy.mjs';
// Layout is evidence from OCR bounding boxes, not object recognition.
export function interpretLayout(lines = []) {
  const valid = lines.filter(l => typeof l?.text === 'string' && Array.isArray(l.box) &&
    l.box.length === 4 && l.box.every(n => Number.isFinite(n) && n >= 0 && n <= 1))
    .slice(0,40).map(l => ({ text: safeScreenText(l.text), box: l.box })).filter(l => l.text);
  const progress = valid.find(l => /(?:^|\s)(?:100|[1-9]?\d)\s*%(?:\s|$)/.test(l.text));
  const error = valid.find(l => /\b(error|failed|exception|access denied)\b/i.test(l.text));
  const complete = valid.find(l => /\b(build succeeded|all tests passed|completed successfully)\b/i.test(l.text));
  const status = error ? 'error' : complete ? 'complete' : progress ? 'progress' : 'unknown';
  return { status, text: valid.map(l => l.text).join(' · ').slice(0,1800),
    region: (error ?? complete ?? progress)?.box[1] < 0.33 ? 'top' :
      (error ?? complete ?? progress)?.box[1] > 0.66 ? 'bottom' : status === 'unknown' ? null : 'middle' };
}
