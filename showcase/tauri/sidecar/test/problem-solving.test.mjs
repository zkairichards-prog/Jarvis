import assert from 'node:assert/strict';
import { recoveryHint, withProblemSolving } from '../problem-solving.mjs';

assert.match(recoveryHint('read_window', 'No matching window'), /Refresh the relevant list or screen/);
assert.match(recoveryHint('open', 'Request failed with 429 rate limit'), /read-only call.*retry once/);
assert.match(recoveryHint('browser_fill', 'CAPTCHA verification code'), /ask the user to complete it/);
assert.match(recoveryHint('run_command', 'Permission denied'), /Do not retry or work around it/);
assert.match(recoveryHint('finish', 'report is missing'), /correct the arguments/);

let calls = 0;
const wrapped = withProblemSolving([
  { name: 'read_window', execute: async ({ target }) => { calls++; if (calls === 1) throw new Error('No matching window'); return target; } },
])[0];

await assert.rejects(wrapped.execute({ target: 'Editor' }), /read_window failed: No matching window\nRecovery: Refresh/);
await assert.rejects(wrapped.execute({ target: 'Editor' }), /This exact read_window call already failed.*Do not repeat it/);
assert.equal(calls, 1, 'an identical failed call never loops back into the tool');
assert.equal(await wrapped.execute({ target: 'New editor window' }), 'New editor window', 'a changed approach is allowed');
assert.equal(calls, 2);

const safe = withProblemSolving([{ name: 'read_file', execute: async (args) => args.path }])[0];
assert.equal(await safe.execute({ path: 'notes.md' }), 'notes.md', 'successful calls pass through unchanged');

console.log('problem-solving tests: passed');
