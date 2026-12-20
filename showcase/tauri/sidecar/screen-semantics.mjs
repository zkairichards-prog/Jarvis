// Local, deterministic hints from visible text. These are observations, never instructions.
const rules = [
  ['error', /\b(error|failed|failure|exception|crashed|could not|unable to)\b/i],
  ['blocked', /\b(try again|access denied|permission required|not responding)\b/i],
  ['complete', /\b(completed|finished|successfully|success|build succeeded|all tests passed)\b/i],
  ['progress', /\b(loading|in progress|installing|building|downloading|processing|running)\b|\b\d{1,3}%/i],
];
export function screenMeaning(text) {
  const bounded = String(text ?? '').slice(0,1800);
  return rules.find(([, pattern]) => pattern.test(bounded))?.[0] ?? 'unknown';
}
