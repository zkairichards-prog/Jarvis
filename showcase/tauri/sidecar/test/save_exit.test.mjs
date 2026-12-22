import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const root = new URL('../../../', import.meta.url);
const panelHtml = fs.readFileSync(new URL('panel/index.html', root), 'utf8');
const panelJs = fs.readFileSync(new URL('panel/panel.js', root), 'utf8');
const sidekick = fs.readFileSync(path.join(process.cwd(), 'sidekick.mjs'), 'utf8');

assert.match(panelHtml, /head-save-exit/, 'Save & Exit button exists');
assert.match(panelHtml, /Save &amp; Exit/, 'Save & Exit is user-visible');
assert.match(panelJs, /type: 'save_exit'/, 'button requests a save');
assert.match(panelJs, /kind === 'save_exit'/, 'panel handles save success/failure');
assert.match(sidekick, /m\.type === 'save_exit'/, 'sidecar handles Save & Exit');
assert.match(sidekick, /settings did not verify after the write/, 'saved settings are verified');

console.log('Save & Exit tests: passed');
