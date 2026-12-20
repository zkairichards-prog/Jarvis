// Check the local Ollama model manifest before transmitting any screen pixels.
export function validLocalVisionTag(tag) {
  return typeof tag === 'string' && /^[a-zA-Z0-9][a-zA-Z0-9._-]*(?::[a-zA-Z0-9][a-zA-Z0-9._-]*)?$/.test(tag) &&
    tag.length <= 100 && !/-cloud(?:$|:)/i.test(tag);
}
export async function visionStatus(tag, { fetchFn = fetch, signal } = {}) {
  if (!validLocalVisionTag(tag)) return { state: 'invalid', message: 'Enter a local Ollama model tag, such as qwen3-vl:4b-instruct.' };
  try {
    const res = await fetchFn('http://127.0.0.1:11434/api/show', {
      method: 'POST', redirect: 'error', headers: { 'content-type': 'application/json' },
      signal: AbortSignal.any([...(signal ? [signal] : []), AbortSignal.timeout(5000)]),
      body: JSON.stringify({ model: tag }),
    });
    if (res.status === 404) return { state: 'missing', message: `Model missing. Run ollama pull ${tag} in PowerShell.` };
    if (!res.ok) return { state: 'unavailable', message: 'Ollama could not inspect this model. Check the local server.' };
    const info = await res.json();
    if (info.remote_model || info.remote_host || /cloud/i.test(String(info.details?.family ?? '')))
      return { state: 'remote', message: 'Choose a local model. Cloud models are not allowed for screen images.' };
    if (!Array.isArray(info.capabilities) || !info.capabilities.includes('vision'))
      return { state: 'incompatible', message: 'This model does not report image-input support. Try qwen3-vl:4b-instruct or update Ollama.' };
    return { state: 'ready', message: `${tag} reports local vision support.` };
  } catch { return { state: 'unavailable', message: 'Cannot reach Ollama at 127.0.0.1:11434. Start Ollama and retry.' }; }
}
