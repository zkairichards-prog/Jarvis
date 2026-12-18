// In-process screen processing fixture and process startup measurements.
// No desktop, model or GPU is involved.
import { performance } from 'node:perf_hooks';
import { spawnSync } from 'node:child_process';
import { safeScreenText } from '../screen-policy.mjs';
import { visionStatus } from '../ollama-vision-status.mjs';
function stats(name, values, cpu) {
 values.sort((a,b)=>a-b);
 const c=process.cpuUsage(cpu);
 console.log(JSON.stringify({name, n:values.length,p50_ms:values[Math.floor(values.length*.5)],
 p95_ms:values[Math.floor(values.length*.95)],cpu_ms:(c.user+c.system)/1000,rss_bytes:process.memoryUsage().rss}));
}
for (const [name, fn] of [
 ['fixture text scrub',()=>safeScreenText('Build complete user@example.com')],
 ['fixture capability check',()=>visionStatus('qwen3-vl:4b-instruct',{fetchFn:async()=>new Response('{"capabilities":["vision"]}')})]
]) {
 const times=[],cpu=process.cpuUsage();
 for(let i=0;i<1000;i++){const t=performance.now();await fn();times.push(performance.now()-t);}
 stats(name,times,cpu);
}
const times=[],cpu=process.cpuUsage();
for(let i=0;i<20;i++){
 const t=performance.now();
 const p=spawnSync(process.execPath,['--input-type=module','-e',"import('./ollama-vision-status.mjs')"],
  {cwd:new URL('..',import.meta.url),stdio:'ignore'});
 if(p.status!==0) throw Error('startup failed');
 times.push(performance.now()-t);
}
stats('Node process + local status module import (Linux/host dependent)',times,cpu);
