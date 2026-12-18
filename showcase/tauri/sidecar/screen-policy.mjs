// Screen data is untrusted. Exclusions apply before reading or interpreting a window.
const sensitive = /lock screen|windows security|credential|password|sign[ -]?in|log[ -]?in|authentication|verification|bank|payment|wallet|cash app|credit card|incognito|private browsing/i;
const secret = /password|passcode|one[- ]time|verification code|api key|secret key|access token|account number|card number|security code|credit card/i;
export const excludedWindow = (front, extra = []) => {
  const label = [front?.app, front?.title, front?.url].filter(Boolean).join(' ');
  return !front?.app || sensitive.test(label) || extra.some(s => typeof s === 'string' && s.trim() && label.toLowerCase().includes(s.trim().toLowerCase()));
};
export function safeScreenText(text) {
  return String(text ?? '').split(/[\n\r]+/).filter(s => !secret.test(s))
    .join(' · ').replace(/\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b/gi, '[email]')
    .replace(/\b(?:\d[ -]?){12,19}\b/g, '[number]').replace(/https?:\/\/\S+/gi, '[web page]').slice(0, 1800);
}
export function needsLocalOcr({ text = '', controls = [] } = {}) {
  // OCR may expose field contents, so never use it on a window with editable or secret controls.
  return !String(text).trim() && !controls.length;
}
