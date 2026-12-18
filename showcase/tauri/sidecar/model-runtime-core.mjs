/** JARVIS-owned boundary between conversation orchestration and model backends. */
export function createModelRuntime({ createApiSession, events, registerMetadata = () => {} }) {
  if (typeof createApiSession !== 'function') throw new TypeError('A model backend must create API sessions.');
  if (typeof events !== 'function') throw new TypeError('A model backend must provide an event iterator.');
  return Object.freeze({
    createApiSession(options) {
      const session = createApiSession(options);
      if (!session || typeof session.prompt !== 'function') throw new TypeError('A model session must provide prompt(input).');
      return session;
    },
    registerMetadata(models) { return registerMetadata(models); },
    events(stream) { return events(stream); },
  });
}
