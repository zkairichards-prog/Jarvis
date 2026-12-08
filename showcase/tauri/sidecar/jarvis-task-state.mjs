// Task lifecycle foundation. Pure state transitions; does not execute tools.
import { randomUUID } from 'node:crypto';
const transitions = Object.freeze({
  planned: ['awaiting_approval', 'cancelled'],
  awaiting_approval: ['approved', 'cancelled'],
  approved: ['running', 'cancelled'],
  running: ['verifying', 'failed', 'cancelled', 'interrupted'],
  verifying: ['completed', 'failed', 'interrupted', 'cancelled'],
  interrupted: ['awaiting_approval', 'cancelled'],
  failed: ['awaiting_approval', 'cancelled'],
  completed: [], cancelled: []
});
export function createTask(title, now = Date.now()) {
  if (typeof title !== 'string' || !title.trim() || title.length > 200) throw new Error('Invalid task title');
  return { id: randomUUID(), title: title.trim(), state: 'planned', revision: 0, updatedAt: now, history: [] };
}
// Only trusted application code may supply approval or verification evidence.
// Model output must never be treated as approval.
export function transitionTask(task, next, { approvedByUser = false, verified = false, now = Date.now() } = {}) {
  if (!Object.hasOwn(transitions, task.state) || !transitions[task.state].includes(next)) throw new Error('Invalid transition');
  if (next === 'approved' && approvedByUser !== true) throw new Error('Explicit user approval required');
  if (next === 'completed' && verified !== true) throw new Error('Completion verification required');
  return { ...task, state: next, revision: task.revision + 1, updatedAt: now,
    history: [...task.history, { from: task.state, to: next, at: now }] };
}
export function recoverTask(task, now = Date.now()) {
  return ['running', 'verifying'].includes(task.state) ? transitionTask(task, 'interrupted', { now }) : task;
}
