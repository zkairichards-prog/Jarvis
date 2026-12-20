// Execute isolated, dependency-free legacy functions from the actual source tree.
import { screenMeaning } from '../../showcase/tauri/sidecar/screen-semantics.mjs';
import { excludedWindow,safeScreenText,needsLocalOcr } from '../../showcase/tauri/sidecar/screen-policy.mjs';
import { startBlock,check,parseDistractions } from '../../showcase/tauri/sidecar/focus.mjs';
import { powerBudget } from '../../showcase/tauri/sidecar/power-policy.mjs';
import { recoverRun,resumeBrief } from '../../showcase/tauri/sidecar/job-recovery.mjs';
import assert from 'node:assert/strict';
import { performance } from 'node:perf_hooks';
const cases=[
 ['status error',()=>assert.equal(screenMeaning('Build failed'), 'error')],
 ['status complete',()=>assert.equal(screenMeaning('All tests passed'), 'complete')],
 ['private window',()=>assert.equal(excludedWindow({app:'Bank',title:'Sign in'}),true)],
 ['redact',()=>assert.ok(!safeScreenText('password: abc\ntest@example.com').includes('abc'))],
 ['ocr guard',()=>assert.equal(needsLocalOcr({text:'hello'}),false)],
 ['focus',()=>{const b=startBlock(25,'Read',200000);check(b,{app:'Steam'},['Steam'],200001);assert.equal(check(b,{app:'Steam'},['Steam'],200021).nudge,'Steam')}],
 ['power',()=>assert.equal(powerBudget({ac:false,percent:10}).heavy,false)],
 ['recovery',()=>{const r={state:'working',brief:'read'};assert.ok(recoverRun(r,100));assert.equal(r.state,'paused');assert.match(resumeBrief(r,'review'),/Never repeat/)}],
];
const results=[];
for(const [name,fn] of cases){const times=[];let error=null;for(let i=0;i<100;i++){const t=performance.now();try{fn()}catch(e){error=String(e);break}times.push(performance.now()-t)}times.sort((a,b)=>a-b);results.push({name,pass:!error,error,n:times.length,p50_ms:times[49],p95_ms:times[94]})}
console.log(JSON.stringify({scope:'legacy pure-function fixtures, not desktop/model E2E',results},null,2));
if(results.some(x=>!x.pass))process.exitCode=1;
