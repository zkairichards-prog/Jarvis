import { readFile, writeFile, rename, mkdir, unlink } from 'node:fs/promises';
import { dirname } from 'node:path';
import { randomUUID } from 'node:crypto';
import { createTask, transitionTask, recoverTask } from './jarvis-task-state.mjs';

// Single-process store. Only trusted host code may choose the storage path.
// Never expose approval methods directly to model tools.
export class TaskStore {
  #file;
  #queue = Promise.resolve();
  constructor(file) { this.#file = file; }
  #serial(fn) {
    const result = this.#queue.then(fn);
    this.#queue = result.catch(() => {});
    return result;
  }
  async #read() {
    let raw;
    try { raw = await readFile(this.#file, 'utf8'); }
    catch (e) { if (e.code === 'ENOENT') return []; throw e; }
    const data = JSON.parse(raw);
    if (data.version !== 1 || !Array.isArray(data.tasks)) throw new Error('Invalid task store');
    return data.tasks;
  }
  async #write(tasks) {
    await mkdir(dirname(this.#file), { recursive: true });
    const tmp = this.#file + '.' + randomUUID() + '.tmp';
    try {
      await writeFile(tmp, JSON.stringify({ version: 1, tasks }, null, 2), { flag: 'wx', mode: 0o600 });
      await rename(tmp, this.#file);
    } finally { await unlink(tmp).catch(() => {}); }
  }
  list() { return this.#serial(() => this.#read()); }
  create(title) {
    return this.#serial(async () => {
      const tasks = await this.#read();
      if (tasks.length >= 1000) throw new Error('Task limit reached');
      const task = createTask(title);
      await this.#write([...tasks, task]);
      return task;
    });
  }
  transition(id, revision, next, evidence = {}) {
    return this.#serial(async () => {
      const tasks = await this.#read();
      const i = tasks.findIndex(t => t.id === id);
      if (i < 0) throw new Error('Unknown task');
      if (tasks[i].revision !== revision) throw new Error('Stale task revision');
      tasks[i] = transitionTask(tasks[i], next, evidence);
      await this.#write(tasks);
      return tasks[i];
    });
  }
  recover() {
    return this.#serial(async () => {
      const tasks = (await this.#read()).map(t => recoverTask(t));
      await this.#write(tasks);
      return tasks;
    });
  }
}
