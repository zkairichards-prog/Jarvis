import fs from 'node:fs/promises';
import path from 'node:path';
import { createHash, randomUUID } from 'node:crypto';

export function actionKey(tool, args) {
  const canonical = (v) => Array.isArray(v) ? v.map(canonical) : v && typeof v === 'object'
    ? Object.fromEntries(Object.keys(v).sort().map(k => [k, canonical(v[k])])) : v;
  return createHash('sha256').update(JSON.stringify([tool, canonical(args ?? null)])).digest('hex');
}

// A durable intent is written before a side effect. Unknown outcomes require human review.
export async function openActionJournal(file) {
  let entries = [];
  try {
    const data = JSON.parse(await fs.readFile(file, 'utf8'));
    if (data.version !== 1 || !Array.isArray(data.entries) || data.entries.some(e => !/^[a-f0-9]{64}$/.test(e.key) || !['pending','done','uncertain'].includes(e.state))) throw new Error('Invalid action journal');
    entries = data.entries;
  } catch (e) { if (e.code !== 'ENOENT') throw e; }
  let chain = Promise.resolve();
  async function persist() {
    await fs.mkdir(path.dirname(file), { recursive: true, mode: 0o700 });
    const tmp = file + '.' + randomUUID() + '.tmp';
    const fh = await fs.open(tmp, 'wx', 0o600);
    try { await fh.writeFile(JSON.stringify({ version: 1, entries })); await fh.sync(); }
    finally { await fh.close(); }
    try { await fs.rename(tmp, file); }
    finally { await fs.rm(tmp, { force: true }).catch(() => {}); }
  }
  function transaction(fn) {
    const p = chain.then(fn);
    chain = p.catch(() => {});
    return p;
  }
  return {
    async run(tool, args, fn) {
      const key = actionKey(tool, args);
      await transaction(async () => {
        if (entries.some(e => e.key === key)) throw new Error('This action already ran or has an uncertain outcome. Inspect its result before continuing; do not repeat it.');
        if (entries.length >= 120) throw new Error('Action journal budget exhausted.');
        const entry = { key, tool, state: 'pending', at: Date.now() };
        entries.push(entry);
        try { await persist(); } catch (e) { entries.pop(); throw e; }
      });
      try {
        const result = await fn();
        await transaction(async () => { entries.find(e => e.key === key).state = 'done'; await persist(); });
        return result;
      } catch (error) {
        await transaction(async () => { entries.find(e => e.key === key).state = 'uncertain'; await persist(); }).catch(() => {});
        throw error;
      }
    },
    snapshot: () => entries.map(e => ({ ...e })),
  };
}
