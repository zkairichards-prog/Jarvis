// Unknown power state is treated conservatively for optional heavy work.
export function powerBudget(power) {
  if (power?.ac === true) return { heavy: true, ocrIntervalMs: 15000, reads: 3 };
  if (power?.ac === false && Number.isFinite(power.percent) && power.percent <= 20)
    return { heavy: false, ocrIntervalMs: 60000, reads: 1 };
  return { heavy: false, ocrIntervalMs: 30000, reads: 2 };
}
export function parsePowerStatus(status) {
  if (typeof status?.ac === 'boolean') return { ac: status.ac, percent: Number.isInteger(status.percent) && status.percent >= 0 && status.percent <= 100 ? status.percent : null };
  if (!status || ![0,1].includes(status.ac)) return { ac: null, percent: null };
  return { ac: status.ac === 1, percent: Number.isInteger(status.percent) && status.percent >= 0 && status.percent <= 100 ? status.percent : null };
}
