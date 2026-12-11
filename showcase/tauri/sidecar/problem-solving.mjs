import { createHash } from 'node:crypto';

const clip = (value, max = 700) => {
  const text = String(value ?? 'Unknown error').replace(/\s+/g, ' ').trim();
  return text.length > max ? `${text.slice(0, max - 1)}…` : text;
};

export function recoveryHint(tool, error) {
  const message = String(error ?? '');
  if (/captcha|verification code|one.time code|multi.factor|\bmfa\b|password|human check/i.test(message))
    return 'A human check or credential step is involved. Stop that path and ask the user to complete it; do not bypass it.';
  if (/permission|not allowed|blocked|denied|safety|forbidden/i.test(message))
    return 'Permission or a safety rule blocked this. Do not retry or work around it; explain the block and ask for an allowed path.';
  if (/not found|no matching|could not find|does not exist|enoent/i.test(message))
    return 'Refresh the relevant list or screen, then use an item that is actually present. Do not guess IDs, labels, or paths.';
  if (/timeout|timed out|network|fetch failed|429|rate.limit|overloaded|temporar/i.test(message))
    return 'For a read-only call, wait briefly and retry once. Before retrying an action, inspect the current state because it may have completed despite the error.';
  if (/invalid|validation|schema|expected|required|missing|malformed|unsupported argument/i.test(message))
    return 'Use the tool description and this error to correct the arguments, changing only what is wrong; then verify the result.';
  return `Treat the ${tool} error as evidence: inspect the current state, identify the cause, try one materially different safe method, and verify it. If blocked again, report what failed and what is needed.`;
}

const fingerprint = (tool, args) => createHash('sha256')
  .update(`${tool}\0${JSON.stringify(args ?? null)}`)
  .digest('hex');

/** Add useful recovery instructions and prevent an agent from looping on one identical failed call. */
export function withProblemSolving(tools) {
  const failed = new Map();
  return tools.map((tool) => ({
    ...tool,
    execute: async (...call) => {
      const args = call[0];
      const key = fingerprint(tool.name, args);
      if (failed.has(key)) {
        throw new Error(`This exact ${tool.name} call already failed. Do not repeat it. ${recoveryHint(tool.name, failed.get(key))}`);
      }
      try {
        return await tool.execute(...call);
      } catch (error) {
        const message = clip(error?.message ?? error);
        failed.set(key, message);
        // Keep the worker's memory bounded on long-running jobs; only fingerprints and short diagnostics are held.
        if (failed.size > 256) failed.delete(failed.keys().next().value);
        throw new Error(`${tool.name} failed: ${message}\nRecovery: ${recoveryHint(tool.name, message)}`);
      }
    },
  }));
}
