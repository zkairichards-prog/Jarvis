// Real local filesystem reads. This is a component benchmark, not model or Windows PC latency.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { performance } from 'node:perf_hooks';
import { createTaskRuntime } from '../task-runtime.mjs';
import { interpretLayout } from '../visual-layout.mjs';
import { screenMeaning } from '../screen-semantics.mjs';
import { powerBudget } from '../power-policy.mjs';
import { recoverRun } from '../job-recovery.mjs';
const dir = await fs.mkdtemp(path.join(os.tmpdir(),'jarvis-bench-'));
const stats = a => { a.sort((x,y)=>x-y); return {p50:a[Math.ceil(a.length*.5)-1],p95:a[Math.ceil(a.length*.95)-1]}; };
const measure = async fn => {const a=[];for(let i=0;i<40;i++){let t=performance.now();await fn();a.push(+(performance.now()-t).toFixed(3));}return stats(a);};
try {
 const files = await Promise.all(Array.from({length:6},async(_,i)=>{const f=path.join(dir,String(i));await fs.writeFile(f,'x'.repeat(65536));return f;}));
 const paths=[...files,...files]; let count=0;
 const tool={name:'read_file',execute:async({path})=>{count++;return fs.readFile(path,'utf8');}};
 const cpu=process.cpuUsage(), rss=process.memoryUsage().rss;
 const baseline=await measure(async()=>{for(const path of paths)await tool.execute({path});});
 const beforeCalls=count;count=0;
 const optimized=await measure(async()=>{const [r]=createTaskRuntime([tool]);const out=await Promise.all(paths.map(path=>r.execute({path})));if(out.some(s=>s.length!==65536))throw Error('bad read');});
 const afterCalls=count;
 const layouts=[{text:'Build failed',box:[0,.1,.5,.1]},{text:'42%',box:[0,.8,.2,.1]}];
 const old=await measure(()=>screenMeaning(layouts.map(l=>l.text).join(' ')));
 const visual=await measure(()=>interpretLayout(layouts));
 const recovery=await measure(()=>recoverRun({state:'working',brief:'test'}));
 const power=await measure(()=>powerBudget({ac:false,percent:15}));
 const [r]=createTaskRuntime([tool]);const ac=new AbortController();ac.abort();let t=performance.now();try{await r.execute({path:files[0]},{signal:ac.signal});}catch{}const cancelMs=+(performance.now()-t).toFixed(3);
 console.log(JSON.stringify({platform:process.platform,node:process.version,iterations:40,units:'ms',filesystem:{baseline,optimized,beforeCalls,afterCalls},screen:{textOnly:old,layout:visual},recovery,power,cancelMs,cpuMicroseconds:process.cpuUsage(cpu),rssDeltaBytes:process.memoryUsage().rss-rss},null,2));
} finally {await fs.rm(dir,{recursive:true,force:true});}
