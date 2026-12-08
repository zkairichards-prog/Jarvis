import test from 'node:test';
import assert from 'node:assert/strict';
import { createTask, transitionTask, recoverTask } from '../jarvis-task-state.mjs';
test('approval and verification required', () => {
  let t = createTask('Prepare a report');
  assert.throws(() => transitionTask(t, 'running'));
  t = transitionTask(t, 'awaiting_approval');
  assert.throws(() => transitionTask(t, 'approved'));
  t = transitionTask(t, 'approved', { approvedByUser: true });
  t = transitionTask(t, 'running');
  t = transitionTask(t, 'verifying');
  assert.throws(() => transitionTask(t, 'completed'));
  t = transitionTask(t, 'completed', { verified: true });
  assert.equal(t.state, 'completed');
  assert.equal(t.revision, 5);
  assert.throws(() => transitionTask(t, 'running'));
});
test('interrupted work requires fresh approval', () => {
  let t = transitionTask(createTask('Report'), 'awaiting_approval');
  t = transitionTask(t, 'approved', { approvedByUser: true });
  t = recoverTask(transitionTask(t, 'running'));
  assert.equal(t.state, 'interrupted');
  assert.throws(() => transitionTask(t, 'running'));
  assert.equal(transitionTask(t, 'awaiting_approval').state, 'awaiting_approval');
});
