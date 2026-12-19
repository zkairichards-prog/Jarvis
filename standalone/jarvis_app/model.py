"""Local Ollama HTTP adapter, no external provider or credentials required."""
import json
import urllib.request

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args): raise ValueError("Redirects are disabled")

class Ollama:
    def __init__(self, model="qwen3:4b"):
        self.model=model
        self.http=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def post(self, endpoint, data, timeout=60):
        req=urllib.request.Request("http://127.0.0.1:11434/api/"+endpoint,
             json.dumps(data).encode(),{"Content-Type":"application/json"})
        return self.http.open(req,timeout=timeout)
    def capabilities(self):
        with self.post("show",{"model":self.model},5) as r: info=json.load(r)
        if info.get("remote_host") or info.get("remote_model") or "-cloud" in self.model.lower():
            raise ValueError("Remote models are not supported")
        return info.get("capabilities",[])
    def stream(self, messages, cancel):
        if "completion" not in self.capabilities(): raise ValueError("Model does not support completion")
        with self.post("chat",{"model":self.model,"messages":messages,"stream":True},120) as r:
            for line in r:
                if cancel.is_set(): return
                item=json.loads(line)
                if item.get("error"): raise RuntimeError(item["error"])
                yield item.get("message",{}).get("content","")
                if item.get("done"): return
