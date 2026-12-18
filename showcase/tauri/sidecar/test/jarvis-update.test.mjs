import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { migrateJarvisRoot } from '../jarvis-data.mjs';
const root = fs.mkdtempSync(path.join(os.tmpdir(),'jarvis-test-'));
try {
  fs.mkdirSync(path.join(root,'Roamies')); fs.writeFileSync(path.join(root,'Roamies','settings.json'),'{}');
  assert.throws(() => migrateJarvisRoot(root, {copy: () => {throw Error('disk full');}}));
  assert.equal(fs.existsSync(path.join(root,'JARVIS')),false);
  assert.equal(migrateJarvisRoot(root),true);
  assert.equal(fs.readFileSync(path.join(root,'JARVIS','settings.json'),'utf8'),'{}');
  assert.equal(fs.existsSync(path.join(root,'Roamies','settings.json')),true);
  assert.equal(migrateJarvisRoot(root),false);

} finally { fs.rmSync(root,{recursive:true,force:true}); }
console.log('JARVIS migration and frame checks passed');
