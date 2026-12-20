import assert from 'node:assert/strict';
import { createTaskRuntime } from '../task-runtime.mjs';
let active = 0, peak = 0, calls = 0, clock = 0;
const delay = () => new Promise(r => setTimeout(r, 10));
const [read, write] = createTaskRuntime([
  { name: 'read_file', execute: async ({ path }) => { calls++; peak = Math.max(peak, ++active); await delay(); active--; return path; } },
  { name: 'write_file', execute: async () => { assert.equal(active, 0); return 'written'; } },
], { concurrency: 2, ttlMs: 10, now: () => clock });
assert.deepEqual(await Promise.all(['a','b','c','a'].map(path => read.execute({path}))), ['a','b','c','a']);
assert.equal(peak, 2);
assert.equal(calls, 3);
await read.execute({path:'a'}); assert.equal(calls, 3);
await write.execute({}); await read.execute({path:'a'}); assert.equal(calls, 4);
clock = 20; await read.execute({path:'a'}); assert.equal(calls, 5);
await assert.rejects(read.execute({path:'z'}, {signal:AbortSignal.abort()}), /cancelled/);
const [limited, finish] = createTaskRuntime([
  { name:'read_file', execute: async () => 'ok' },
  { name:'finish', execute: async () => 'reported' },
], { maxCalls: 1 });
await limited.execute({});
await assert.rejects(limited.execute({}), /budget/);
assert.equal(await finish.execute({}), 'reported');
console.log('task runtime passed');
