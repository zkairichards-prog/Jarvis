import assert from 'node:assert/strict';
import { canStartScheduledWork, resourceSnapshot } from '../resources.mjs';

const normal = resourceSnapshot({ totalMemory: 16 * 1024 ** 3, freeMemory: 4 * 1024 ** 3, processRss: 512 * 1024 ** 2, cpuCount: 12, platform: 'win32' });
assert.deepEqual(normal, { memoryUsedPct: 75, memoryUsedGb: 12, memoryTotalGb: 16, processMemoryMb: 512, cpuCount: 12, platform: 'win32', pressure: 'normal' });
assert.equal(resourceSnapshot({ totalMemory: 100, freeMemory: 8 }).pressure, 'high');
assert.equal(resourceSnapshot({ totalMemory: 100, freeMemory: 18 }).pressure, 'elevated');
assert.equal(resourceSnapshot({}).pressure, 'unknown');
assert.equal(canStartScheduledWork(normal, {ac:1,percent:100}), true);
assert.equal(canStartScheduledWork(resourceSnapshot({ totalMemory: 100, freeMemory: 8 }), {ac:1}), false, 'scheduled work waits during high RAM pressure');
console.log('resource snapshot tests: passed');
