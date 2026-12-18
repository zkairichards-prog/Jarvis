// JARVIS-owned orchestration utilities. No provider SDK or desktop dependencies.
export function pointScaleFor(id = '') { return /qwen3[-_.]?vl|qwen3[._]?[56](?![\d])/i.test(id) ? 'norm1000' : 'pixels'; }
export function registerModelMetadata() { /* metadata remains owned by the provider adapter */ }
export function nextRetry({ kind, attempts, verified = false }) {
  return kind === 'read' && attempts < 2 ? 'retry' : verified ? 'continue' : 'review';
}
