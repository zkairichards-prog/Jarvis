// Optional local window frames. The helper requires a temporary file which is removed immediately.
import fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { createHash } from 'node:crypto';

export function createFrameSampler({ enabled = () => false, capture, now = Date.now, minMs = 15000, busy = () => false } = {}) {
  let last = 0, hash = '', running = false, epoch = 0;
  function pause() { epoch++; hash = ''; last = 0; }
  async function sample(snapshot) {
    if (!enabled() || busy() || running || !snapshot?.app || snapshot.skipped || now() - last < minMs) return null;
    const current = epoch;
    running = true; last = now();
    let dir;
    try {
      dir = await fs.mkdtemp(path.join(os.tmpdir(), 'jarvis-frame-'));
      const file = path.join(dir, 'window.jpg');
      await capture(file, 'front');
      const bytes = await fs.readFile(file);
      if (!enabled() || current !== epoch || bytes.length > 4_000_000) return null;
      const digest = createHash('sha256').update(bytes).digest('hex');
      if (digest === hash) return null;
      hash = digest;
      return { changed: true, digest }; // No image leaves this local sampler.
    } finally {
      if (dir) await fs.rm(dir, { recursive: true, force: true }).catch(() => {});
      running = false;
    }
  }
  return { sample, pause };
}
