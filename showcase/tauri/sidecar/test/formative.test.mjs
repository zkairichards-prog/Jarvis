import assert from 'node:assert/strict';
import { createFormativeTool, formativePage, FORMATIVE_LOGIN } from '../formative.mjs';
import { redactArgs } from '../safety.mjs';

const assignment = 'https://app.formative.com/formatives/example';
const executed = [];
const prompts = [];
let reply = 'no';
let pages = [];
const tool = createFormativeTool({
  open: (url) => { executed.push(['open', url]); return 'opened'; },
  read: (target) => { executed.push(['read', target]); return 'assignment'; },
  act: (target, steps) => { executed.push(['act', target, steps]); return 'done'; },
  front: async () => pages.shift() ?? { url: assignment, window: 42 },
  ask: async (question) => { prompts.push(question); return reply; },
  isYes: (value) => value === 'yes',
  allowActions: () => true,
});

for (const url of ['https://app.formative.com.evil.example/', 'http://app.formative.com/',
  'https://app.formative.com:1234/', 'https://user:pass@app.formative.com/', 'https://localhost/']) {
  assert.equal(formativePage(url), null);
}
assert.equal(await tool.execute({ action: 'open' }), 'opened');
assert.deepEqual(executed.pop(), ['open', FORMATIVE_LOGIN]);
pages = [{ url: FORMATIVE_LOGIN, window: 42 }];
await assert.rejects(tool.execute({ action: 'read' }), /sign in yourself/);
assert.equal(await tool.execute({ action: 'read' }), 'assignment');
assert.deepEqual(executed.pop(), ['read', 'window:42']);
const fill = { action: 'fill', field: 'Question 1', answer: 'My reviewed answer' };
await tool.execute(fill);
assert.equal(prompts.length, 0, 'the task instruction authorizes ordinary field entry without a per-field prompt');
assert.deepEqual(executed.pop(), ['act', 'window:42', [{ do: 'fill', field: fill.field, text: fill.answer }]]);
assert.equal(redactArgs('formative', fill).answer, '[18 chars]');
reply = 'yes';
pages = [{ url: assignment, window: 42 }, { url: assignment + '/other', window: 42 }];
await assert.rejects(tool.execute({ action: 'submit', label: 'Submit' }), /assignment or permissions changed/);
assert.deepEqual(executed, []);
await tool.execute({ action: 'submit', label: 'Submit assignment' });
assert.deepEqual(executed.pop(), ['act', 'window:42', [{ do: 'click_text', text: 'Submit assignment' }]]);
assert.match(prompts.at(-1).placeholder, /Submit the assignment/);
console.log('Formative handoff and approval tests passed.');
