import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtemp, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { TaskStore } from '../jarvis-task-store.mjs';
test('persists tasks and rejects stale transitions', async () => {
  const dir = await mkdtemp(join(tmpdir(), 'jarvis-'));
  try {
    const file = join(dir, 'tasks.json');
    const store = new TaskStore(file);
    const [a,b] = await Promise.all([store.create('Report'), store.create('Notes')]);
    assert.notEqual(a.id,b.id);
    assert.equal((await new TaskStore(file).list()).length,2);
    let t = await store.transition(a.id,0,'awaiting_approval');
    await assert.rejects(store.transition(a.id,0,'cancelled'), /Stale/);
    await assert.rejects(store.transition(a.id,t.revision,'approved'), /approval/);
    t = await store.transition(a.id,t.revision,'approved',{approvedByUser:true});
    t = await store.transition(a.id,t.revision,'running');
    const restarted = new TaskStore(file);
    const recovered = await restarted.recover();
    assert.equal(recovered.find(x=>x.id===a.id).state,'interrupted');
    await assert.rejects(restarted.transition(a.id,t.revision+1,'running'));
  } finally { await rm(dir,{recursive:true,force:true}); }
});
