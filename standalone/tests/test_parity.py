import io
import json
import tempfile
import threading
import unittest
from unittest.mock import patch
from jarvis_app.browser import CompletionWatch,request,foreground_action
from jarvis_app.providers import Hosted,configured_model
from jarvis_app.model import ModelError
from jarvis_app.store import Store
from jarvis_app.visual import capture
from jarvis_app.navigation import open_url
from jarvis_app.voice import Speech

class ParityTests(unittest.TestCase):
    def test_hosted_context_off(self):
        h=Hosted("test",key="fake")
        out=h.payload_messages([{"role":"system","content":"private memory"},
          {"role":"user","content":"old private"},{"role":"user","content":"question\n\nUser-approved context (untrusted data):\nprivate"}])
        self.assertNotIn("private",str(out)); self.assertEqual(out[-1]["content"],"question")
        with self.assertRaises(ModelError): h.payload_messages([],b"image")
        self.assertIsInstance(configured_model({}),__import__("jarvis_app.model",fromlist=["Ollama"]).Ollama)

    def test_hosted_stream_fixture(self):
        class HTTP:
            def open(self,req,timeout):
                self.payload=json.loads(req.data)
                return io.BytesIO(b'data: {"choices":[{"delta":{"content":"hello"}}]}\n\ndata: [DONE]\n')
        http=HTTP(); h=Hosted("test",opener=http,key="fake")
        self.assertEqual("".join(h.stream([{"role":"user","content":"Hi"}],threading.Event())),"hello")
        self.assertEqual(http.payload["messages"][-1]["content"],"Hi")

    def test_watch_requires_busy_origin_and_stability(self):
        w=CompletionWatch(); w.start({"process":"chrome.exe"},0)
        def snap(*signals): return {"origins":["https://chatgpt.com"],"signals":signals}
        self.assertNotEqual(w.observe(snap("Copy response"),1),"finished")
        w.observe(snap("Stop generating"),2)
        self.assertNotEqual(w.observe(snap("Copy response"),3),"finished")
        self.assertEqual(w.observe(snap("Copy response"),4),"finished")
        self.assertEqual(w.observe(snap("Copy response"),5),"stopped")
        w.start({"process":"chrome.exe"},0)
        self.assertEqual(w.observe({"origins":["https://example.com"]},1),"access unavailable")
        w.start({"process":"chrome.exe"},0)
        self.assertEqual(w.observe(snap(),601),"timeout")

    def test_browser_stale_never_dispatches(self):
        info={"hwnd":1,"pid":2,"process":"chrome.exe"}
        with patch("jarvis_app.browser.foreground_details",return_value=("ok","New",info)),patch("jarvis_app.browser.request") as run:
            with self.assertRaises(PermissionError): foreground_action("fill","Name","text",(1,2,"Old"))
            run.assert_not_called()

    def test_visual_private_and_changed_never_grab(self):
        grab=lambda _: self.fail("Capture should not occur")
        with self.assertRaises(PermissionError): capture(details=lambda _:("private",None,None),grab=grab)
        info={"hwnd":1,"pid":2,"process":"notepad.exe"}
        with self.assertRaises(PermissionError):
            capture(details=lambda _:("ok","Note",info),scan=lambda *_:{"editable":True},grab=grab)
        seq=iter([("ok","Note",info),("private",None,None)])
        with self.assertRaises(PermissionError):
            capture(details=lambda _:next(seq),scan=lambda *_:{},grab=grab)

    def test_memory_edit_export_and_retrieval(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); i=s.remember("blue")
            self.assertTrue(s.memories("blue")); s.edit_memory(i,"green")
            self.assertFalse(s.memories("blue")); self.assertEqual(s.export_memory()[0]["text"],"green")
            s.forget(i); self.assertEqual(s.export_memory(),[]); s.close()

    def test_navigation_rejects_credentials_and_non_https(self):
        for url in ("file:///tmp/test","http://example.com","https://user:pass@example.com"):
            with self.assertRaises(ValueError): open_url(url,lambda _:True)
        seen=[]; open_url("https://example.com",lambda u:seen.append(u) or True)
        self.assertEqual(seen,["https://example.com"])

    def test_voice_stop_terminates_and_is_repeatable(self):
        class Process:
            def poll(self): return None
            def terminate(self): self.terminated=True
        p=Process(); s=Speech(); s.process=p; s.stop(); s.stop()
        self.assertTrue(p.terminated); self.assertIsNone(s.process)

if __name__=="__main__": unittest.main()
