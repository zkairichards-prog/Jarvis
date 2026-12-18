import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { classifyWindow, visionResult, validVisionModel } from '../screen-vision.mjs';
import { localTextStream, loopbackEndpoint } from '../local-transport.mjs';
import { reviewJournal, reviewSummary } from '../job-recovery.mjs';
import { openActionJournal } from '../action-journal.mjs';
const front = { id: 12, app: 'Viewer', title: 'Diagram' };
let captures = 0, requests = 0;
const capture = async () => { captures++; return { window: front, image: 'YWJj' }; };
const fetchFn = async (url, options) => {
  requests++; if (url.endsWith('/api/show')) return new Response(JSON.stringify({capabilities:['vision']}));
  assert.equal(url, 'http://127.0.0.1:11434/api/chat');
  assert.equal(options.redirect, 'error'); assert.equal(JSON.parse(options.body).keep_alive, 0);
  return new Response(JSON.stringify({ message: { content: '{"scene":"chart"}' } }));
};
assert.equal(await classifyWindow({ front, capture, model: 'vision:4b', fetchFn, exclusions: ['Viewer'] }), 'unknown');
assert.equal(captures, 0); assert.equal(requests, 0);
assert.equal(await classifyWindow({ front, capture, model: 'vision:4b', fetchFn }), 'chart');
assert.equal(await classifyWindow({ front, capture: async () => ({ window: { ...front, id: 13 }, image: 'YWJj' }), model: 'vision', fetchFn }), 'unknown');
assert.equal(requests, 3);
assert.equal(visionResult('{"scene":"send email"}'), 'unknown');
assert.equal(visionResult('invalid'), 'unknown');
assert.equal(validVisionModel('https://remote'), false);
const controller = new AbortController(); controller.abort();
assert.equal(await classifyWindow({ front, capture, model: 'vision', fetchFn, signal: controller.signal }), 'unknown');
assert.equal(loopbackEndpoint('https://example.com'), null);
assert.equal(loopbackEndpoint('http://user:pass@localhost/v1'), null);
const stream = async function* () {
  yield* localTextStream({ baseUrl: 'http://127.0.0.1:1234/v1', model: 'test', messages: [],
    fetchFn: async () => new Response('data: {"choices":[{"delta":{"content":"Hi"}}]}\n\ndata: [DONE]\n') });
};
assert.equal((await Array.fromAsync(stream()))[0].text, 'Hi');
await assert.rejects(async () => Array.fromAsync(localTextStream({ baseUrl: 'http://localhost/v1', fetchFn: async () => new Response('data: {}\n') })), /ended/);
const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'jarvis-review-'));
try {
  assert.equal((await reviewJournal(dir)).available, false);
  const file = path.join(dir, '.action-journal.json');
  const journal = await openActionJournal(file);
  await journal.run('read', {}, async () => 'ok');
  await assert.rejects(journal.run('send', {}, async () => { throw new Error('interrupted'); }));
  const review = await reviewJournal(dir);
  assert.deepEqual(review, { available: true, done: 1, uncertain: 1 });
  assert.match(reviewSummary(review), /uncertain/);
  const restarted = await openActionJournal(file);
  await assert.rejects(restarted.run('send', {}, async () => assert.fail('duplicate')));
  await fs.writeFile(file, '{broken');
  await assert.rejects(reviewJournal(dir), /cannot be read/);
} finally { await fs.rm(dir, { recursive: true, force: true }); }
console.log('0.1.74 local vision policy, transport and recovery regression fixtures passed');
