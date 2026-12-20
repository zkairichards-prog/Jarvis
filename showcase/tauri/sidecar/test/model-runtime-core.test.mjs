import assert from 'node:assert/strict';
import { createModelRuntime } from '../model-runtime-core.mjs';

const seen = [];
const runtime = createModelRuntime({
  createApiSession: (options) => { seen.push(options); return { prompt: async () => 'ok', options }; },
  events: (stream) => stream,
});
const options = { provider: 'test-provider', model: 'test-model', tools: [] };
const session = runtime.createApiSession(options);
assert.equal(session.options, options, 'the JARVIS runtime passes session config to the backend');
assert.equal(runtime.events('event-stream'), 'event-stream', 'the runtime owns the event boundary');
assert.equal(seen.length, 1);
assert.throws(() => createModelRuntime({ events: () => {} }), /create API sessions/);
assert.throws(() => createModelRuntime({ createApiSession: () => ({}), events: () => {} }).createApiSession({}), /prompt\(input\)/);
console.log('JARVIS model runtime contract tests passed.');
