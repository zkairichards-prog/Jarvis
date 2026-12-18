// The current provider adapter is intentionally isolated here. JARVIS-owned
// chat and task code use this contract, so the API backend can be replaced
// without rewriting the interface, tools, memory, or task runner.
import { Agent } from '@kenkaiiii/gg-agent';
import { registerRuntimeModels } from '@kenkaiiii/gg-core';
import { agentEvents } from './agentstream.mjs';
import { createModelRuntime } from './model-runtime-core.mjs';

export const modelRuntime = createModelRuntime({
  createApiSession: (options) => new Agent(options),
  events: agentEvents,
  registerMetadata: registerRuntimeModels,
});
