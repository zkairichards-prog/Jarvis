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
