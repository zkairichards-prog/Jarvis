import { createHash } from 'node:crypto';

const clip = (value, max = 700) => {
  const text = String(value ?? 'Unknown error').replace(/\s+/g, ' ').trim();
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
};

const READ_ONLY_TOOLS = new Set([
  'browser_read', 'list_commitments', 'list_files', 'list_jobs', 'list_windows',
  'read_file', 'read_window', 'search_files', 'take_screenshot',
]);

export function failureKind(error) {
  const message = String(error ?? '');
  if (/captcha|verification code|one.time code|multi.factor|\bmfa\b|password|human check/i.test(message)) return 'human-check';
  if (/permission|not allowed|blocked|denied|safety|forbidden/i.test(message)) return 'permission';
  if (/not found|no matching|could not find|does not exist|enoent/i.test(message)) return 'stale-target';
  if (/timeout|timed out|network|fetch failed|429|rate.limit|overloaded|temporar/i.test(message)) return 'transient';
  if (/invalid|validation|schema|expected|required|missing|malformed|unsupported argument/i.test(message)) return 'invalid-input';
  return 'unknown';
}

export function recoveryHint(tool, error) {
  const message = String(error ?? '');
  const kind = failureKind(message);
  if (kind === 'human-check')
    return 'A human check or credential step is involved. Stop that path and ask the user to complete it; do not bypass it.';
  if (kind === 'permission')
    return 'Permission or a safety rule blocked this. Do not retry or work around it; explain the block and ask for an allowed path.';
  if (kind === 'stale-target')
    return 'Refresh the relevant list or screen, then use an item that is actually present. Do not guess IDs, labels, or paths.';
  if (kind === 'transient')
    return 'For a read-only call, wait briefly and retry once. Before retrying an action, inspect the current state because it may have completed despite the error.';
  if (kind === 'invalid-input')
    return 'Use the tool description and this error to correct the arguments, changing only what is wrong; then verify the result.';
  return `Treat the ${tool} error as evidence: inspect the current state, identify the cause, try one materially different safe method, and verify it. If blocked again, report what failed and what is needed.`;
}

function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') {
    return `{${Object.keys(value).sort().map((key) => `${JSON.stringify(key)}:${canonical(value[key])}`).join(',')}}`;
  }
  return JSON.stringify(value) ?? String(value);
}

const fingerprint = (tool, args) => createHash('sha256')
  .update(`${tool}\0${canonical(args ?? null)}`)
  .digest('hex');

/** Guide recovery, permit one delayed retry only for known read-only tools, and prevent identical action loops. */
export function withProblemSolving(tools, { retryDelayMs = 350, wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms)) } = {}) {
  const failed = new Map();
  return tools.map((tool) => ({
    ...tool,
    execute: async (...call) => {
      const args = call[0];
      const key = fingerprint(tool.name, args);
      const previous = failed.get(key);
      if (previous) {
        const retryableRead = previous.kind === 'transient' && READ_ONLY_TOOLS.has(tool.name) && !previous.retryUsed;
        if (retryableRead) {
          previous.retryUsed = true;
          await wait(retryDelayMs);
        } else {
          throw new Error(`This exact ${tool.name} call already failed. Do not repeat it. ${recoveryHint(tool.name, previous.message)}`);
        }
      }
      try {
        const result = await tool.execute(...call);
        failed.delete(key);
        return result;
      } catch (error) {
        const message = clip(error?.message ?? error);
        failed.set(key, { message, kind: failureKind(message), retryUsed: previous?.retryUsed ?? false });
        // Keep the worker's memory bounded on long-running jobs; only fingerprints and short diagnostics are held.
        if (failed.size > 256) failed.delete(failed.keys().next().value);
        throw new Error(`${tool.name} failed: ${message}\nRecovery: ${recoveryHint(tool.name, message)}`);
      }
    },
  }));
}
