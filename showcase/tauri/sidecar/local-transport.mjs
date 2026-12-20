// Small tool-free OpenAI-compatible transport for explicitly configured loopback servers.
// No redirects, no implicit credentials, no automatic retries.
export function loopbackEndpoint(base) {
  try {
    const u = new URL(base);
    if (u.protocol !== 'http:' || !['127.0.0.1','localhost','[::1]'].includes(u.hostname) ||
        u.username || u.password || u.search || u.hash) return null;
    u.pathname = u.pathname.replace(/\/$/, '') + '/chat/completions';
    return u.href;
  } catch { return null; }
}
export async function* localTextStream({ baseUrl, model, messages, signal, fetchFn = fetch }) {
  const url = loopbackEndpoint(baseUrl);
  if (!url) throw new Error('Local transport requires a loopback HTTP endpoint');
  const res = await fetchFn(url, { method: 'POST', redirect: 'error', signal,
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ model, messages, stream: true }) });
  if (!res.ok || !res.body) throw new Error('Local model request failed');
  const reader = res.body.getReader(), decoder = new TextDecoder();
  let buffer = '', received = 0;
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      received += value.byteLength;
      if (received > 8_000_000) throw new Error('Local model response exceeds limit');
      buffer += decoder.decode(value, { stream: true });
      let end;
      while ((end = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, end).trim(); buffer = buffer.slice(end + 1);
        if (!line.startsWith('data:')) continue;
        const data = line.slice(5).trim();
        if (data === '[DONE]') return;
        const event = JSON.parse(data);
        const text = event.choices?.[0]?.delta?.content;
        if (typeof text === 'string' && text) yield { type: 'text_delta', text };
      }
    }
    throw new Error('Local model stream ended before completion');
  } finally { await reader.cancel().catch(() => {}); reader.releaseLock(); }
}
