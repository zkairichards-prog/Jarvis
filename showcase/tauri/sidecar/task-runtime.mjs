import { createHash } from 'node:crypto';

const READS = new Set(['read_file', 'list_files', 'search_files', 'list_windows']);
const keyOf = (name, args) => createHash('sha256').update(JSON.stringify([name, Object.entries(args ?? {}).sort(([a], [b]) => a.localeCompare(b))])).digest('hex');

// Per-run cache and concurrency budget. Mutations form barriers and invalidate cached reads.
export function createTaskRuntime(tools, { concurrency = 3, ttlMs = 1500, maxCalls = 120, now = Date.now } = {}) {
  if (!Number.isInteger(concurrency) || concurrency < 1) throw new RangeError('Invalid concurrency');
  if (!Number.isInteger(maxCalls) || maxCalls < 1) throw new RangeError('Invalid task budget');
  const cache = new Map(), pending = new Map(), queue = [];
  let active = 0, generation = 0, calls = 0, barrier = Promise.resolve(), reads = new Set();
  async function slot(fn, signal) {
    if (signal?.aborted) throw new Error('Task cancelled');
    if (active >= concurrency) await new Promise((resolve, reject) => {
      const item = { resolve, reject, signal };
      item.abort = () => { const i = queue.indexOf(item); if (i >= 0) queue.splice(i, 1); reject(new Error('Task cancelled')); };
      queue.push(item); signal?.addEventListener('abort', item.abort, { once: true });
    });
    else active++;
    try { if (signal?.aborted) throw new Error('Task cancelled'); return await fn(); }
    finally {
      const next = queue.shift();
      if (next) { next.signal?.removeEventListener('abort', next.abort); next.resolve(); }
      else active--;
    }
  }
  return tools.map(tool => ({ ...tool, execute: (...call) => {
    const [args, ctx] = call;
    if (tool.name !== 'finish' && ++calls > maxCalls) {
      return Promise.reject(new Error('Task action budget reached. Stop and report progress or request a new task.'));
    }
    if (!READS.has(tool.name)) {
      const before = [barrier, ...reads];
      generation++; cache.clear(); pending.clear();
      const next = Promise.allSettled(before).then(() => {
        if (ctx?.signal?.aborted) throw new Error('Task cancelled');
        return tool.execute(...call);
      });
      barrier = next.catch(() => {});
      return next;
    }
    const key = keyOf(tool.name, args), gen = generation;
    const work = barrier.then(() => {
      if (ctx?.signal?.aborted) throw new Error('Task cancelled');
      const hit = cache.get(key);
      if (hit && now() - hit.at < ttlMs) return hit.value;
      if (pending.has(key)) return pending.get(key);
      const result = slot(() => tool.execute(...call), ctx?.signal).then(value => {
        if (generation === gen) {
          if (cache.size >= 64) cache.delete(cache.keys().next().value);
          cache.set(key, { at: now(), value });
        }
        return value;
      }).finally(() => { if (pending.get(key) === result) pending.delete(key); });
      pending.set(key, result);
      return result;
    });
    reads.add(work);
    work.then(() => reads.delete(work), () => reads.delete(work));
    return work;
  }, ...(READS.has(tool.name) ? {} : { executionMode: 'sequential' }) }));
}
