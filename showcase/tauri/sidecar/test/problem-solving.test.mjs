import assert from 'node:assert/strict';
import { failureKind, recoveryHint, withProblemSolving } from '../problem-solving.mjs';

assert.match(recoveryHint('read_window', 'No matching window'), /Refresh the relevant list or screen/);
assert.match(recoveryHint('open', 'Request failed with 429 rate limit'), /read-only call.*retry once/);
assert.match(recoveryHint('browser_fill', 'CAPTCHA verification code'), /ask the user to complete it/);
assert.match(recoveryHint('run_command', 'Permission denied'), /Do not retry or work around it/);
assert.match(recoveryHint('finish', 'report is missing'), /correct the arguments/);
assert.equal(failureKind('429 rate limit'), 'transient');
assert.equal(failureKind('Permission denied'), 'permission');

let calls = 0;
const wrapped = withProblemSolving([
  { name: 'read_window', execute: async ({ target }) => { calls++; if (calls === 1) throw new Error('No matching window'); return target; } },
])[0];

await assert.rejects(wrapped.execute({ target: 'Editor' }), /read_window failed: No matching window\nRecovery: Refresh/);
await assert.rejects(wrapped.execute({ target: 'Editor' }), /This exact read_window call already failed.*Do not repeat it/);
assert.equal(calls, 1, 'an identical failed call never loops back into the tool');
assert.equal(await wrapped.execute({ target: 'New editor window' }), 'New editor window', 'a changed approach is allowed');
assert.equal(calls, 2);

let readAttempts = 0, delays = 0;
const readRetry = withProblemSolving([
  { name: 'read_file', execute: async () => { readAttempts++; if (readAttempts === 1) throw new Error('temporary network timeout'); return 'fresh contents'; } },
], { retryDelayMs: 20, wait: async (ms) => { assert.equal(ms, 20); delays++; } })[0];
await assert.rejects(readRetry.execute({ path: 'notes.md' }), /temporary network timeout/);
assert.equal(await readRetry.execute({ path: 'notes.md' }), 'fresh contents', 'transient read-only failures get one delayed retry');
assert.equal(readAttempts, 2);
assert.equal(delays, 1);

let actionAttempts = 0;
const actionRetry = withProblemSolving([
  { name: 'browser_click', execute: async () => { actionAttempts++; throw new Error('temporary network timeout'); } },
], { retryDelayMs: 0, wait: async () => {} })[0];
await assert.rejects(actionRetry.execute({ target: 'Send' }), /temporary network timeout/);
await assert.rejects(actionRetry.execute({ target: 'Send' }), /inspect the current state/);
assert.equal(actionAttempts, 1, 'actions are never retried blindly after a transient failure');

let exhaustedReads = 0;
const exhaustedRetry = withProblemSolving([
  { name: 'read_file', execute: async () => { exhaustedReads++; throw new Error('temporary network timeout'); } },
], { retryDelayMs: 0, wait: async () => {} })[0];
await assert.rejects(exhaustedRetry.execute({ path: 'notes.md' }));
await assert.rejects(exhaustedRetry.execute({ path: 'notes.md' }), /temporary network timeout/);
await assert.rejects(exhaustedRetry.execute({ path: 'notes.md' }), /Do not repeat it/);
assert.equal(exhaustedReads, 2, 'read-only retries are capped at one after the first failure');

let canonicalCalls = 0;
const canonicalRetry = withProblemSolving([
  { name: 'read_window', execute: async () => { canonicalCalls++; throw new Error('no matching window'); } },
])[0];
await assert.rejects(canonicalRetry.execute({ app: 'Editor', title: 'Draft' }));
await assert.rejects(canonicalRetry.execute({ title: 'Draft', app: 'Editor' }), /exact read_window call already failed/);
assert.equal(canonicalCalls, 1, 'argument key order cannot evade duplicate failure detection');

const safe = withProblemSolving([{ name: 'read_file', execute: async (args) => args.path }])[0];
assert.equal(await safe.execute({ path: 'notes.md' }), 'notes.md', 'successful calls pass through unchanged');

console.log('problem-solving tests: passed');
