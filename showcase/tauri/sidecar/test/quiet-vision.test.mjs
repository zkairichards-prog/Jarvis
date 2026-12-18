import assert from 'node:assert/strict';
import { visionStatus, validLocalVisionTag } from '../ollama-vision-status.mjs';
import { classifyWindow } from '../screen-vision.mjs';
import { createScreenWatch } from '../screenwatch.mjs';
const response = (data, status=200) => new Response(JSON.stringify(data), {status});
assert.equal(validLocalVisionTag('qwen3-vl:4b-instruct'), true);
assert.equal(validLocalVisionTag('qwen3:4b-cloud'), false);
assert.equal((await visionStatus('qwen3:4b', {fetchFn: async()=>response({capabilities:['completion']})})).state, 'incompatible');
assert.equal((await visionStatus('missing', {fetchFn: async()=>response({},404)})).state, 'missing');
assert.equal((await visionStatus('v', {fetchFn: async()=>response({capabilities:['vision'],remote_host:'remote'})})).state, 'remote');
assert.equal((await visionStatus('v', {fetchFn: async()=>{throw Error()}})).state, 'unavailable');
const front = {id:1,app:'Viewer',title:'Diagram'};
let captures=0, requests=0;
const capture = async()=>{captures++;return {window:front,image:'YWJj'}};
const fetchFn = async(url, opts)=>{
  requests++;
  if(url.endsWith('/api/show')) return response({capabilities:['vision']});
  assert.equal(url,'http://127.0.0.1:11434/api/chat');
  return response({message:{content:'{"scene":"chart"}'}});
};
assert.equal(await classifyWindow({front,capture,model:'qwen3:4b',fetchFn:async()=>response({capabilities:['completion']})}), 'unknown');
assert.equal(captures,0);
assert.equal(await classifyWindow({front,capture,model:'qwen3-vl:4b-instruct',fetchFn}), 'chart');
assert.equal(captures,1); assert.equal(requests,2);
let enabled=true, changes=[], calls=0;
const watch=createScreenWatch({enabled:()=>enabled,readFront:async()=>front,
 readWindow:async()=>({window:front,texts:['Build complete'],controls:[]}),
 readVision:async()=>{calls++;return 'chart'},visionEnabled:()=>true,
 onChange:s=>changes.push(s)});
await new Promise(r=>setTimeout(r,20));
assert.equal(watch.snapshot().text,'Build complete'); assert.equal(calls,0);
enabled=false; watch.setEnabled(); assert.equal(watch.snapshot(),null); watch.stop();
console.log('Quiet screen sampling and local vision capability fixtures passed');
