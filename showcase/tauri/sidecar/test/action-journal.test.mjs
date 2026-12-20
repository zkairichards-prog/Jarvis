import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { openActionJournal, actionKey } from '../action-journal.mjs';
const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'jarvis-journal-test-'));
try {
 const file = path.join(dir, 'journal.json');
 assert.equal(actionKey('send',{a:1,b:2}), actionKey('send',{b:2,a:1}));
 let j = await openActionJournal(file), n = 0;
 await j.run('write', {path:'a'}, async () => ++n);
 await assert.rejects(j.run('write',{path:'a'}, async () => ++n), /already/);
 await assert.rejects(j.run('send',{to:'test'}, async () => { n++; throw Error('lost response'); }), /lost response/);
 j = await openActionJournal(file);
 await assert.rejects(j.run('send',{to:'test'}, async () => ++n), /uncertain/);
 assert.equal(n,2);
 assert.deepEqual(j.snapshot().map(e=>e.state), ['done','uncertain']);
 await fs.writeFile(file,'broken');
 await assert.rejects(openActionJournal(file));
} finally { await fs.rm(dir,{recursive:true,force:true}); }
console.log('action journal passed');
