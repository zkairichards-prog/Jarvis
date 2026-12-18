import assert from 'node:assert/strict';
import { createScreenWatch } from '../screenwatch.mjs';
const wait = () => new Promise(r=>setTimeout(r,20));
let enabled = true, ocr = 0, snap;
const watch = createScreenWatch({
 enabled:()=>enabled, intervalMs:60000, readFront:async()=>({id:1,app:'Viewer',title:'Diagram'}),
 readWindow:async()=>({window:{id:1,app:'Viewer'},texts:[],controls:[]}),
 ocrEnabled:()=>true, readOcr:async()=>{ocr++;return {window:{id:1,app:'Viewer'},text:'Build complete'};},
 onChange:s=>{snap=s;}
});
await wait(); assert.equal(ocr,1); assert.match(snap.text,/Build complete/);
watch.setIntervalMs(1000); await wait(); assert.equal(ocr,1,'OCR is rate limited');
enabled=false; watch.setEnabled(); assert.equal(watch.snapshot(),null); watch.stop();
console.log('screen OCR fallback passed');
