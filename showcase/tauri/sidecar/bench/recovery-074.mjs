import { performance } from 'node:perf_hooks';
import { reviewJournal } from '../job-recovery.mjs';
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
const dir = await fs.mkdtemp(path.join(os.tmpdir(), 'jarvis-bench-'));
try {
  const entries = Array.from({length: 120}, (_,i) => ({key: i.toString(16).padStart(64,'0'), tool: 'read_file', state:'done'}));
  await fs.writeFile(path.join(dir,'.action-journal.json'), JSON.stringify({version:1, entries}));
  async function measure(name, fn) {
    const times = [], cpu = process.cpuUsage();
    for (let i=0;i<500;i++) { const start=performance.now(); await fn(); times.push(performance.now()-start); }
    times.sort((a,b)=>a-b); const c=process.cpuUsage(cpu);
    console.log(JSON.stringify({name, n:times.length, p50_ms:times[250], p95_ms:times[475], cpu_ms:(c.user+c.system)/1000, rss_bytes:process.memoryUsage().rss}));
  }
  await measure('baseline JSON read/parse only (fixture)', async()=>JSON.parse(await fs.readFile(path.join(dir,'.action-journal.json'),'utf8')));
  await measure('0.1.74 read/validate/count (fixture)', ()=>reviewJournal(dir));
} finally { await fs.rm(dir,{recursive:true,force:true}); }
