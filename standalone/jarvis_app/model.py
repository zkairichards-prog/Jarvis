"""Loopback-only model adapter with explicit capability checks and streamed replies."""
import base64
import json
import re
import urllib.error
import urllib.request
import time

TAG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*(?::[A-Za-z0-9][A-Za-z0-9._-]*)?$")

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise ValueError("Redirects are disabled")

class ModelError(Exception):
    pass

class Ollama:
    def __init__(self, model="qwen3:4b", opener=None, fast_answers=False):
        if not isinstance(model, str) or len(model) > 100 or not TAG.fullmatch(model) or "cloud" in model.casefold():
            raise ModelError("Choose a local Ollama model tag, for example qwen3:4b.")
        self.model = model
        self.fast_answers = bool(fast_answers)
        self.allow_tool_fallback = False
        self.http = opener or urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())

    def request(self, endpoint, data=None, timeout=15):
        req = urllib.request.Request("http://127.0.0.1:11434/api/" + endpoint,
            None if data is None else json.dumps(data).encode("utf-8"),
            {"Content-Type": "application/json"})
        try:
            return self.http.open(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise ModelError(f"Model {self.model} was not found. Open Ollama and check your installed models.") from e
            raise ModelError(f"Ollama returned HTTP {e.code}.") from e
        except OSError as e:
            raise ModelError("Cannot reach local Ollama. Start Ollama, then retry the request.") from e

    def json_response(self, endpoint, data=None, timeout=5):
        with self.request(endpoint, data, timeout) as r:
            raw = r.read(2_000_001)
            if len(raw) > 2_000_000:
                raise ModelError("Unexpectedly large response from Ollama.")
            return json.loads(raw)

    def models(self):
        items = self.json_response("tags").get("models", [])
        return sorted({m.get("name", "") for m in items if isinstance(m, dict) and isinstance(m.get("name"),str) and TAG.fullmatch(m.get("name", "")) and "cloud" not in m["name"].casefold()})

    def capabilities(self):
        info = self.json_response("show", {"model": self.model})
        if info.get("remote_host") or info.get("remote_model") or "cloud" in str(info.get("details",{}).get("family","")).casefold():
            raise ModelError("Remote models are not enabled in JARVIS.")
        caps = info.get("capabilities", [])
        return caps if isinstance(caps, list) else []

    def tool_turn(self, messages, tools, cancel):
        """One non-streamed tool decision. Final ordinary chat remains streamed."""
        if cancel.is_set(): return {}
        payload={"model":self.model,"messages":messages,"tools":tools,"stream":False,
                 "options":{"num_ctx":8192,"num_predict":768},"keep_alive":"2m"}
        if self.fast_answers: payload["think"]=False
        obj=self.json_response("chat",payload,timeout=90)
        if obj.get("error") or not isinstance(obj.get("message"),dict):
            raise ModelError("Invalid tool response from Ollama.")
        message=obj["message"]
        if not isinstance(message.get("content",""),str): raise ModelError("Invalid model content.")
        return message

    def stream(self, messages, cancel, image=None):
        if cancel.is_set():
            return
        caps = self.capabilities()
        if "completion" not in caps:
            raise ModelError("This installed model does not report text generation support.")
        if image is not None:
            if "vision" not in caps:
                raise ModelError("Select an installed vision model such as qwen3-vl:4b-instruct.")
            messages = [dict(m) for m in messages]
            messages[-1]["images"] = [base64.b64encode(image).decode("ascii")]
        if cancel.is_set():
            return
        total = 0
        started = time.monotonic()
        # A finite socket timeout and overall output budget bound a hung model.
        payload = {"model":self.model, "messages":messages, "stream":True,
                   "options":{"num_ctx":4096,"num_predict":768}, "keep_alive":"2m"}
        if self.fast_answers and "thinking" in caps:
            payload["think"]=False
        with self.request("chat", payload, 90) as r:
            while not cancel.is_set():
                if time.monotonic() - started > 180:
                    raise ModelError("The local model exceeded the time limit.")
                line = r.readline(256_001)
                if not line or len(line) > 256_000:
                    raise ModelError("The local model response ended unexpectedly.")
                item = json.loads(line)
                if item.get("error"):
                    raise ModelError("The local model reported an inference error.")
                chunk = item.get("message", {}).get("content", "")
                if not isinstance(chunk, str):
                    raise ModelError("Invalid model response.")
                total += len(chunk)
                if total > 60_000:
                    raise ModelError("The response exceeded the output budget.")
                if chunk and not cancel.is_set():
                    yield chunk
                if item.get("done") is True:
                    return
