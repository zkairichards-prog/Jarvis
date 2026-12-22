// JARVIS-owned Ollama client. This module has no gg-core or JARVISs runtime dependency.

export const OLLAMA_DEFAULT_URL = 'http://127.0.0.1:11434';

export function ollamaUrl(env = process.env) {
  const raw = String(env.OLLAMA_HOST || env.JARVIS_OLLAMA_HOST || OLLAMA_DEFAULT_URL).trim();
  try {
    const u = new URL(raw);
    if (!/^https?:$/.test(u.protocol) || u.username || u.password) return OLLAMA_DEFAULT_URL;
    return u.origin;
  } catch {
    return OLLAMA_DEFAULT_URL;
  }
}

export async function discoverOllama({ baseUrl = ollamaUrl(), fetchImpl = globalThis.fetch, timeoutMs = 1500 } = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), timeoutMs);
  try {
    const r = await fetchImpl(`${baseUrl}/api/tags`, { signal: ctrl.signal });
    if (!r.ok) throw new Error(`Ollama returned HTTP ${r.status}`);
    const data = await r.json();
    return (Array.isArray(data.models) ? data.models : []).map((m) => ({
      id: m.name,
      name: m.name,
      size: m.size,
      modifiedAt: m.modified_at,
      details: m.details ?? {},
    }));
  } finally {
    clearTimeout(timer);
  }
}

export async function ollamaChat({
  model,
  messages,
  baseUrl = ollamaUrl(),
  fetchImpl = globalThis.fetch,
  signal,
  onToken,
} = {}) {
  if (!model) throw new Error('A local Ollama model is required.');
  if (!Array.isArray(messages)) throw new Error('Messages must be an array.');
  const r = await fetchImpl(`${baseUrl}/api/chat`, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ model, messages, stream: !!onToken }),
    signal,
  });
  if (!r.ok) throw new Error(`Ollama returned HTTP ${r.status}`);
  if (!onToken) {
    const data = await r.json();
    return data.message?.content ?? '';
  }
  if (!r.body) throw new Error('Ollama returned no streaming body.');
  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  let buffer = '', full = '';
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    while (true) {
      const nl = buffer.indexOf('\n');
      if (nl < 0) break;
      const line = buffer.slice(0, nl).trim();
      buffer = buffer.slice(nl + 1);
      if (!line) continue;
      const event = JSON.parse(line);
      const token = event.message?.content ?? '';
      if (token) { full += token; onToken(token); }
      if (event.done) return full;
    }
  }
  return full;
}
