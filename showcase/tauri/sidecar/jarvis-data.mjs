// Copy the legacy data tree once. Keep the original for rollback.
import fs from 'node:fs';
import path from 'node:path';
import { createHash } from 'node:crypto';

function hashFile(file) {
  const hash = createHash('sha256'), fd = fs.openSync(file, 'r'), buf = Buffer.allocUnsafe(1024 * 1024);
  try { for (;;) { const n = fs.readSync(fd, buf); if (!n) break; hash.update(buf.subarray(0, n)); } }
  finally { fs.closeSync(fd); }
  return hash.digest('hex');
}
function manifest(root) {
  const out = [];
  function walk(dir, rel = '') {
    for (const ent of fs.readdirSync(dir, { withFileTypes: true }).sort((a,b) => a.name.localeCompare(b.name))) {
      const r = path.join(rel, ent.name), p = path.join(root, r);
      if (ent.isDirectory()) walk(p, r);
      else if (ent.isFile()) out.push([r, hashFile(p)]);
      else throw new Error('Data contains a link or unsupported file');
    }
  }
  walk(root);
  return JSON.stringify(out);
}

export function migrateJarvisRoot(base, { copy = fs.cpSync } = {}) {
  const legacy = path.join(base, 'Roamies'), target = path.join(base, 'JARVIS');
  if (fs.existsSync(target) || !fs.existsSync(legacy)) return false;
  const temp = fs.mkdtempSync(path.join(base, '.jarvis-migrate-'));
  try {
    const dest = path.join(temp, 'data');
    const before = manifest(legacy);
    copy(legacy, dest, { recursive: true, errorOnExist: true, force: false });
    if (manifest(dest) !== before || manifest(legacy) !== before) throw new Error('Legacy data changed during migration');
    fs.renameSync(dest, target);
    return true;
  } finally { fs.rmSync(temp, { recursive: true, force: true }); }
}
