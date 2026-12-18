// Recovery never invokes a tool. A reviewed resume starts a new bounded run with the old journal.
export function recoverRun(record, now = Date.now()) {
  if (!['working','waiting','paused'].includes(record.state)) return false;
  record.state = 'paused';
  record.ask = null;
  record.workFrom = null;
  record.tool = null;
  record.ended = now;
  record.seen = true;
  record.told = true;
  record.reason = 'Paused after interruption. Review the checkpoint and action journal before resuming.';
  return true;
}
export function resumeBrief(record, instruction) {
  if (record.state !== 'paused') throw new Error('Only paused runs can be resumed.');
  return 'Resume the original task after user review. Inspect existing outputs and the action journal first. Never repeat pending, uncertain or completed actions. Verify current state before continuing.\nOriginal task: ' + record.brief + '\nUser review: ' + instruction;
}

// Read-only review. Missing journals are possible for runs interrupted before startup.
import fs from 'node:fs/promises';
import path from 'node:path';
export async function reviewJournal(dir) {
  let data;
  try { data = JSON.parse(await fs.readFile(path.join(dir, '.action-journal.json'), 'utf8')); }
  catch (e) {
    if (e.code === 'ENOENT') return { available: false, done: 0, uncertain: 0 };
    throw new Error('Action journal cannot be read. Inspect the run folder before starting a new task.');
  }
  if (data.version !== 1 || !Array.isArray(data.entries) || data.entries.length > 120 ||
      data.entries.some(e => !e || !/^[a-f0-9]{64}$/.test(e.key) ||
        !['pending','done','uncertain'].includes(e.state) || typeof e.tool !== 'string')) {
    throw new Error('Action journal is invalid. Recovery is blocked.');
  }
  return { available: true, done: data.entries.filter(e => e.state === 'done').length,
    uncertain: data.entries.filter(e => e.state !== 'done').length };
}
export function reviewSummary(review) {
  return review.available ? `Journal: ${review.done} completed, ${review.uncertain} pending or uncertain. Uncertain actions remain blocked.`
    : 'No action journal was found. Check the run folder and external outcomes before resuming.';
}
