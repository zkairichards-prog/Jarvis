import io
import json
import queue
import tempfile
import threading
import time
import unittest
from pathlib import Path
from jarvis_app.commands import parse_command,list_workspace
from jarvis_app.desktop import classify_window
from jarvis_app.engine import Worker
from jarvis_app.lifecycle import Instance,startup_command
from jarvis_app.model import Ollama,ModelError
from jarvis_app.store import Store

class FixtureHttp:
    def __init__(self, caps=("completion",), reply=None, remote=False):
        self.caps=caps; self.payloads=[]; self.reply=reply; self.remote=remote
    def open(self,req,timeout):
        self.payloads.append((req.full_url,req.data))
        endpoint=req.full_url.rsplit("/",1)[-1]
        if endpoint=="show":
            obj={"capabilities":list(self.caps)}
            if self.remote: obj["remote_host"]="https://example.invalid"
            return io.BytesIO(json.dumps(obj).encode())
        if endpoint=="tags": return io.BytesIO(b'{"models":[{"name":"qwen3:4b"},{"name":"qwen3:cloud"}]}')
        return io.BytesIO(self.reply if self.reply is not None else b'{"message":{"content":"Hello "},"done":false}\n{"message":{"content":"world"},"done":true}\n')

class RuntimeTests(unittest.TestCase):
    def test_model_stream_payload_and_filter(self):
        http=FixtureHttp()
        adapter=Ollama(opener=http)
        self.assertEqual(adapter.models(),["qwen3:4b"])
        self.assertEqual("".join(adapter.stream([{"role":"user","content":"Hello"}],threading.Event())),"Hello world")
        body=json.loads(http.payloads[-1][1])
        self.assertTrue(body["stream"])
        self.assertEqual(body["options"]["num_ctx"],4096)
        self.assertTrue(all(url.startswith("http://127.0.0.1:11434/") for url,_ in http.payloads))
    def test_fast_answers_only_when_supported(self):
        for caps in [("completion","thinking"),("completion",)]:
            http=FixtureHttp(caps)
            list(Ollama(opener=http,fast_answers=True).stream([],threading.Event()))
            payload=json.loads(http.payloads[-1][1])
            self.assertEqual("think" in payload,"thinking" in caps)
            if "think" in payload: self.assertIs(payload["think"],False)

    def test_vision_requires_capability(self):
        for http in [FixtureHttp(),FixtureHttp(["completion","vision"],remote=True)]:
            with self.assertRaises(ModelError):
                list(Ollama(opener=http).stream([{"role":"user","content":"Describe"}],threading.Event(),image=b"image"))
            self.assertEqual(len(http.payloads),1)
        http=FixtureHttp(["completion","vision"])
        list(Ollama("qwen3-vl:4b-instruct",opener=http).stream([{"role":"user","content":"Describe"}],threading.Event(),image=b"image"))
        self.assertEqual(json.loads(http.payloads[-1][1])["messages"][-1]["images"],["aW1hZ2U="])
    def test_incomplete_stream_and_cloud_are_rejected(self):
        for model in ["qwen3:cloud","https://somewhere.invalid",""]:
            with self.assertRaises(ModelError): Ollama(model)
        with self.assertRaises(ModelError):
            list(Ollama(opener=FixtureHttp(reply=b'{"message":{"content":"part"}}\n')).stream([],threading.Event()))
        c=threading.Event(); c.set(); http=FixtureHttp()
        self.assertEqual(list(Ollama(opener=http).stream([],c)),[])
        self.assertEqual(http.payloads,[])
    def test_private_title_and_process(self):
        self.assertEqual(classify_window("Report","notepad.exe"),("ok","Report"))
        for title,process in [("Password reset","notepad.exe"),("Document","Family Safety.exe"),("Document","keepass.exe"),("New tab","chrome.exe")]:
            self.assertEqual(classify_window(title,process,["keepass","chrome"]),("private",None))
        self.assertEqual(classify_window("JARVIS — Command Center","JARVIS.exe"),("self",None))
        self.assertEqual(classify_window("Report",""),("private",None))
    def test_deterministic_commands(self):
        self.assertEqual(parse_command("open Calculator"),("open_app","Calculator"))
        self.assertEqual(parse_command("remember: blue project"),("remember","blue project"))
        self.assertIsNone(parse_command("open arbitrary.exe"))
        self.assertIsNone(parse_command("open Calculator and run a program"))
        with tempfile.TemporaryDirectory() as d:
            Path(d,"sample.txt").write_text("sample")
            self.assertEqual(list_workspace(d),[("File","sample.txt")])
    def test_single_instance(self):
        with tempfile.TemporaryDirectory() as d:
            a=Instance(Path(d)); b=Instance(Path(d))
            self.assertFalse(a.already); self.assertTrue(b.already)
            b.close(); a.close()
            c=Instance(Path(d)); self.assertFalse(c.already); c.close()
        self.assertTrue(startup_command().endswith("--startup"))
    def test_worker_pause_and_cancel_race(self):
        class Waiting:
            def stream(self,msg,cancel,image=None):
                yield "partial"
                cancel.wait(2)
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); q=queue.Queue(); w=Worker(s,q.put,Waiting)
            j=s.enqueue("draft"); w.start(j)
            self.assertEqual(q.get(timeout=2),("chunk",j,"partial"))
            s.checkpoint(j,"partial")
            w.stop(); w.cancel_final=True
            event=q.get(timeout=2)
            self.assertEqual(event[0],"end")
            self.assertTrue(w.finish(*event[1:]))
            self.assertEqual(s.job(j)["state"],"cancelled")
            self.assertFalse(w.finish(*event[1:]))
            self.assertEqual(s.job(j)["result"],"partial")
            s.close()
    def test_queue_and_restart_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d)
            a=s.enqueue("first"); b=s.enqueue("second")
            self.assertEqual(s.queued(),a)
            s.transition(a,"queued","running","draft")
            s.checkpoint(a,"part")
            self.assertEqual(s.queued(),b)
            s.close(); s=Store(d)
            self.assertEqual(s.job(a)["result"],"part")
            self.assertEqual(s.job(b)["state"],"paused")
            self.assertIsNone(s.queued())
            s.close()
    def test_routine_coalesces_missed_intervals(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); r=s.routine("Draft a reminder",60,now=10)
            s.enable_routine(r,True,now=10)
            self.assertEqual(len(s.due(10000)),1)
            self.assertEqual(s.due(10000),[])
            s.close(); s=Store(d)
            self.assertEqual(s.due(10000),[])
            self.assertEqual(len(s.jobs()),1)
            self.assertEqual(s.jobs()[0]["state"],"paused")
            s.close()

if __name__=="__main__": unittest.main()
