import { parsePowerStatus, powerBudget } from './power-policy.mjs';
// Small, on-demand resource snapshot for the Home status panel. No sampling loop or history is kept.
const gb = (bytes) => Math.round((Number(bytes) || 0) / 1024 ** 3 * 10) / 10;
const mb = (bytes) => Math.round((Number(bytes) || 0) / 1024 ** 2);

export function resourceSnapshot({ totalMemory, freeMemory, processRss, cpuCount, platform } = {}) {
  const total = Math.max(0, Number(totalMemory) || 0);
  const free = Math.max(0, Math.min(total, Number(freeMemory) || 0));
  const usedPct = total ? Math.round((total - free) / total * 100) : null;
  return {
    memoryUsedPct: usedPct,
    memoryUsedGb: gb(total - free),
    memoryTotalGb: gb(total),
    processMemoryMb: mb(processRss),
    cpuCount: Math.max(0, Number(cpuCount) || 0),
    platform: String(platform || 'unknown'),
    pressure: usedPct === null ? 'unknown' : usedPct >= 92 ? 'high' : usedPct >= 82 ? 'elevated' : 'normal',
  };
}

// New scheduled runs wait through severe memory pressure; they remain due and retry on the next scheduler tick.
export const canStartScheduledWork = (snapshot, power = null) => snapshot?.pressure !== 'high' && (snapshot?.platform !== 'win32' || powerBudget(parsePowerStatus(power)).heavy);
