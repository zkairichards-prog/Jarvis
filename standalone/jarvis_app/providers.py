"""Optional OpenAI API adapter. No automatic fallback or implicit context export."""
import json
import os
import re
import urllib.error
import urllib.request
from .model import ModelError, NoRedirect, Ollama

class Hosted:
    endpoint="https://api.openai.com/v1/chat/completions"
    def __init__(self, model, opener=None, key=None, allow_context=False):
        if not isinstance(model,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}",model):
            raise ModelError("Enter a valid hosted model ID.")
        self.model=model
        self.key=key if key is not None else os.environ.get("OPENAI_API_KEY","")
        self.http=opener or urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        self.allow_context=bool(allow_context)

    def capabilities(self):
        # Advertise only the base protocol. Tool and vision support vary by model.
        return ["completion"]

    def payload_messages(self,messages,image=None):
        if self.allow_context:
            out=[dict(m) for m in messages]
        else:
            # Only the explicit current user request, without injected local context.
            users=[m["content"].split("\n\nUser-approved context (untrusted data):\n",1)[0]
                   for m in messages if m.get("role")=="user"]
            out=[{"role":"system","content":"You are a helpful assistant. Do not claim actions you have not performed."},
                 {"role":"user","content":users[-1] if users else ""}]
        if image is not None:
            if not self.allow_context: raise ModelError("Hosted image transfer is disabled.")
            raise ModelError("Hosted image input is not implemented; use the local vision model.")
        return out

    def stream(self,messages,cancel,image=None):
        if cancel.is_set(): return
        if not self.key: raise ModelError("Set OPENAI_API_KEY in the JARVIS process environment to use hosted models.")
        payload={"model":self.model,"messages":self.payload_messages(messages,image),"stream":True}
        req=urllib.request.Request(self.endpoint,json.dumps(payload).encode(),
            {"Authorization":"Bearer "+self.key,"Content-Type":"application/json"})
        try:
            with self.http.open(req,timeout=45) as response:
                total=0
                while not cancel.is_set():
                    line=response.readline(256001)
                    if not line: raise ModelError("Hosted stream ended before completion.")
                    if len(line)>256000: raise ModelError("Hosted response exceeds the size limit.")
                    if not line.startswith(b"data:"): continue
                    data=line[5:].strip()
                    if data==b"[DONE]": return
                    obj=json.loads(data)
                    for choice in obj.get("choices",[]):
                        chunk=choice.get("delta",{}).get("content")
                        if isinstance(chunk,str):
                            total+=len(chunk)
                            if total>60000: raise ModelError("Hosted response exceeds the size limit.")
                            yield chunk
        except urllib.error.HTTPError as e:
            raise ModelError(f"Hosted provider returned HTTP {e.code}. Check the model and API account.") from None
        except OSError:
            raise ModelError("Cannot reach the hosted provider.") from None

def configured_model(settings):
    if settings.get("provider","local")=="hosted":
        return Hosted(settings.get("hosted_model","gpt-4.1-mini"),
                      allow_context=settings.get("hosted_context",False))
    model=Ollama(settings.get("model","qwen3:4b"),fast_answers=settings.get("fast_answers",False))
    model.allow_tool_fallback=bool(settings.get("tool_fallback",False))
    return model
