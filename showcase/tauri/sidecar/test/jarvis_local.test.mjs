import assert from 'node:assert/strict';
import { discoverOllama, ollamaChat, ollamaUrl } from '../jarvis_local.mjs';

assert.equal(ollamaUrl({ JARVIS_OLLAMA_HOST: 'http://127.0.0.1:11434' }), 'http://127.0.0.1:11434');
assert.equal(ollamaUrl({ JARVIS_OLLAMA_HOST: 'file:///tmp' }), 'http://127.0.0.1:11434');

const tags = await discoverOllama({
  timeoutMs: 100,
  fetchImpl: async (url) => {
    assert.equal(url, 'http://127.0.0.1:11434/api/tags');
    return { ok: true, json: async () => ({ models: [{ name: 'qwen3:4b', size: 123 }, { name: 'qwen3-vl:4b-instruct' }] }) };
  },
});
assert.deepEqual(tags.map((m) => m.id), ['qwen3:4b', 'qwen3-vl:4b-instruct']);

const streamed = await ollamaChat({
  model: 'qwen3:4b',
  messages: [{ role: 'user', content: 'Hello' }],
  fetchImpl: async (_url, init) => ({
    ok: true,
    body: new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode('{"message":{"content":"Hello"},"done":false}\n'));
        controller.enqueue(new TextEncoder().encode('{"message":{"content":" JARVIS"},"done":true}\n'));
        controller.close();
      },
    }),
  }),
  onToken: () => {},
});
assert.equal(streamed, 'Hello JARVIS');
console.log('JARVIS local Ollama tests: passed');
