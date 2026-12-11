// A stale screen read must be refreshed before desktop actions. Runs on every OS with a fake hands helper.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'jarvis-screen-preflight-'));
const log = path.join(dir, 'calls.jsonl'), screen = path.join(dir, 'screen.json'), helper = path.join(dir, 'hands.mjs');
process.env.ROAMIES_HANDS = helper;
process.env.HYPRLAND_INSTANCE_SIGNATURE = 'test';
fs.writeFileSync(helper, `import fs from 'node:fs';
const a = process.argv.slice(2), screen = ${JSON.stringify(screen)}, log = ${JSON.stringify(log)};
fs.appendFileSync(log, JSON.stringify(a) + '\\n');
let out;
if (a[0] === 'ui') out = JSON.parse(fs.readFileSync(screen, 'utf8'));
else if (a[0] === 'windows') out = { ok: true, windows: [] };
else if (a[0] === 'act') out = { ok: true, window: JSON.parse(fs.readFileSync(screen, 'utf8')).window, done: JSON.parse(a[1]).steps.map(s => s.do), controls: JSON.parse(fs.readFileSync(screen, 'utf8')).controls };
else out = { ok: true };
console.log(JSON.stringify(out));
`);

const { createTools } = await import('../tools.mjs');
const { tools } = createTools({ allowActions: () => true, ui: () => {}, ask: async () => false, openUrl: async () => {}, onCommitments: () => {}, showList: () => {}, fmtWhen: String, commitmentsText: () => '', userName: 'Test' });
const tool = (name) => tools.find((x) => x.name === name);
const view = (prefix, title = 'Board') => ({ ok: true, window: { id: 7, app: 'TaskDesk', title },
  controls: Array.from({ length: 10 }, (_, i) => ({ id: i + 1, role: 'button', label: `${prefix} ${i}` })), texts: [] });
const countActs = () => fs.readFileSync(log, 'utf8').trim().split('\n').map(JSON.parse).filter((x) => x[0] === 'act').length;
const ctx = { toolCallId: 'screen-check' };

fs.writeFileSync(screen, JSON.stringify(view('Old page')));
await tool('read_window').execute({ target: 'TaskDesk' }, ctx);
fs.writeFileSync(screen, JSON.stringify(view('New page')));
const before = countActs();
await assert.rejects(tool('act_in_app').execute({ target: 'TaskDesk', steps: [{ do: 'click_text', text: 'Continue' }] }, ctx),
  /screen changed since the last read.*I did not act[\s\S]*New page 0[\s\S]*Call read_window/);
assert.equal(countActs(), before, 'a substantially changed view never reaches the action helper');

await tool('read_window').execute({ target: 'TaskDesk' }, ctx);
await tool('act_in_app').execute({ target: 'TaskDesk', steps: [{ do: 'click_text', text: 'Continue' }] }, ctx);
assert.equal(countActs(), before + 1, 'a fresh read permits a new target');

await tool('read_window').execute({ target: 'TaskDesk' }, ctx);
fs.writeFileSync(screen, JSON.stringify(view('New page', 'Confirm changes')));
await assert.rejects(tool('act_in_app').execute({ target: 'TaskDesk', steps: [{ do: 'click_text', text: 'Continue' }] }, ctx), /window title changed/);
assert.equal(countActs(), before + 1, 'a changed title also stops action');

console.log('screen preflight tests: changed views pause actions until refreshed');
