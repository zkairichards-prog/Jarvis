// Local CPU microbenchmarks only. No model, screenshots, Windows or network involved.
import { performance } from 'node:perf_hooks';
import { visionResult } from '../screen-vision.mjs';
import { interpretLayout } from '../visual-layout.mjs';
const lines = [{ text: 'Build complete', x: 0, y: 0, width: 150, height: 20 }];
function bench(name, fn, n = 20000) {
  for (let i = 0; i < 500; i++) fn();
  const samples = [];
  const cpu = process.cpuUsage(), start = performance.now();
  for (let i = 0; i < n; i++) {
    const t = performance.now(); fn(); samples.push(performance.now() - t);
  }
  samples.sort((a,b) => a-b);
  const usage = process.cpuUsage(cpu);
  console.log(JSON.stringify({ name, n, p50_ms: samples[Math.floor(n*.5)], p95_ms: samples[Math.floor(n*.95)],
    elapsed_ms: performance.now()-start, cpu_ms: (usage.user+usage.system)/1000, rss_bytes: process.memoryUsage().rss }));
}
bench('0.1.73 layout parser (fixture)', () => interpretLayout(lines));
bench('0.1.74 scene response validator (fixture, different operation)', () => visionResult('{"scene":"chart"}'));
