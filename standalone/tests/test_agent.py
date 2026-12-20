import io
import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from jarvis_app.agent import ToolSession,run_agent,calculate,AgentError
from jarvis_app.workspace import Workspace
from jarvis_app.store import Store
from jarvis_app.resources import budget,status
from jarvis_app import screen
from jarvis_app.model import Ollama

def call(name,**args):
    return {"function":{"name":name,"arguments":args}}

class ToolFixture:
    def __init__(self,turns):
        self.turns=iter(turns); self.messages=[]
    def capabilities(self): return ["completion","tools"]
    def tool_turn(self,messages,schemas,cancel):
        self.messages.append(list(messages)); return next(self.turns)
    def stream(self,messages,cancel,image=None):
        yield "Bounded summary"

def messages():
    return [{"role":"system","content":"Test"},{"role":"user","content":"Inspect this test workspace"}]

class AgentTests(unittest.TestCase):
    def test_calc_limits(self):
        self.assertEqual(calculate("2*(3+4)**2"),98)
        for expr in ("__import__('os')","2**5000","[1,2]","True","1e300","(1).__class__"):
            with self.assertRaises((ValueError,SyntaxError)): calculate(expr)
    def test_scoped_files_and_search(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d); (root/"report.txt").write_text("success\napi_key=private\ncompleted",encoding="utf-8")
            (root/".env").write_text("private")
            (root/"secret.txt").write_text("private")
            (root/"binary.exe").write_bytes(b"test")
            w=Workspace(root)
            self.assertEqual(w.list(),["report.txt"])
            self.assertEqual(w.read("report.txt"),"success\n[redacted]\ncompleted")
            self.assertEqual(w.search("completed")[0]["line"],3)
            for p in ("../outside.txt","..\\outside.txt","secret.txt",".env","binary.exe","C:\\Windows\\file.txt","report.txt:stream"):
                with self.assertRaises((PermissionError,FileNotFoundError)): w.read(p)
    def test_agent_uses_tool_results(self):
        fixture=ToolFixture([{"tool_calls":[call("calculate",expression="3*7")]},{"content":"The answer is 21."}])
        s=ToolSession(); progress=[]
        result="".join(run_agent(fixture,messages(),threading.Event(),s,progress.append))
        self.assertEqual(result,"The answer is 21.")
        self.assertEqual(s.calls,1)
        self.assertIn('"data": 21',fixture.messages[1][-1]["content"])
        self.assertTrue(progress)
    def test_unknown_tool_blocked_before_first_read(self):
        fixture=ToolFixture([{"tool_calls":[call("calculate",expression="1+1"),call("send",text="external")]}])
        s=ToolSession()
        with self.assertRaises(AgentError):
            list(run_agent(fixture,messages(),threading.Event(),s,lambda _:None))
        self.assertEqual(s.calls,0)
    def test_repeated_reads_and_failed_calls_cached(self):
        s=ToolSession(); cancel=threading.Event()
        with patch.object(s,"invoke",wraps=s.invoke) as inv:
            out=s.execute_batch([call("calculate",expression="2+2"),call("calculate",expression="2+2")],cancel)
            self.assertEqual(inv.call_count,1)
            self.assertEqual(out[0],out[1])
            for _ in range(2): s.execute_batch([call("calculate",expression="1/0")],cancel)
            self.assertEqual(inv.call_count,2)
    def test_round_limit_and_cancellation(self):
        s=ToolSession()
        from jarvis_app.agent import MAX_ROUNDS
        fixture=ToolFixture([{"tool_calls":[call("calculate",expression="2+2")]}]*MAX_ROUNDS)
        self.assertEqual("".join(run_agent(fixture,messages(),threading.Event(),s,lambda _:None)),"Bounded summary")
        self.assertEqual(s.calls,MAX_ROUNDS)
        c=threading.Event(); c.set()
        self.assertEqual(s.execute_batch([call("calculate",expression="2+2")],c),[])
    def test_tool_response_wire(self):
        class HTTP:
            def open(self,req,timeout):
                payload=json.loads(req.data)
                assert payload["stream"] is False and payload["tools"]
                return io.BytesIO(json.dumps({"message":{"content":"","tool_calls":[call("calculate",expression="2+2")]}}).encode())
        m=Ollama(opener=HTTP())
        self.assertEqual(m.tool_turn(messages(),ToolSession().schemas,threading.Event())["tool_calls"][0],call("calculate",expression="2+2"))
    def test_missing_capability_refuses_scoped_task(self):
        f=ToolFixture([]); f.capabilities=lambda:["completion"]
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            with self.assertRaises(AgentError):
                list(run_agent(f,messages(),threading.Event(),ToolSession(d),lambda _:None))
    def test_followups_and_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); a=s.enqueue("first"); b=s.followup(a,"second")
            s.release_followups(); self.assertEqual(s.job(b)["state"],"waiting")
            self.assertFalse(s.can_resume(b))
            s.transition(a,"queued","running"); s.transition(a,"running","completed",result="evidence")
            s.release_followups(); self.assertEqual(s.job(b)["state"],"queued")
            self.assertEqual(s.parent_result(b),"evidence")
            s.release_followups(); self.assertEqual(len(s.jobs()),2)
            s.close(); s=Store(d); self.assertEqual(s.job(b)["state"],"paused")
            self.assertTrue(s.can_resume(b)); s.close()
    def test_failed_followup_does_not_run(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); a=s.enqueue("first"); b=s.followup(a,"second")
            s.transition(a,"queued","cancelled")
            s.release_followups(); self.assertEqual(s.job(b)["state"],"paused")
            self.assertFalse(s.can_resume(b)); self.assertIsNone(s.queued()); s.close()
    def test_memory_cache_invalidated(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); self.assertEqual(s.memories("blue"),[])
            i=s.remember("blue project"); value=s.memories("blue")
            self.assertEqual(value[0]["id"],i)
            value[0]["text"]="mutated"
            self.assertEqual(s.memories("blue")[0]["text"],"blue project")
            s.forget(i); self.assertEqual(s.memories("blue"),[]); s.close()
    def test_screen_redaction_and_failure(self):
        raw={"labels":["Build completed","email test@example.com","Password: abc","card number 1234567890123456"],"editable":True}
        value=screen.interpret(raw)
        self.assertEqual(value["status"],"complete")
        self.assertIn("[email]",value["text"]); self.assertNotIn("abc",value["text"])
        self.assertTrue(value["editable"]); self.assertIsNone(screen.interpret({"private":True,"labels":["test"]}))
        self.assertEqual(screen.meaning("running but failed"),"error")
        with patch("jarvis_app.desktop.foreground_details",return_value=("private",None,None)),patch.object(screen,"scan_uia") as fn:
            self.assertEqual(screen.capture_context(semantic=True),("private",None)); fn.assert_not_called()
        info={"hwnd":1,"pid":2,"process":"notepad.exe"}
        with patch("jarvis_app.desktop.foreground_details",side_effect=[("ok","Test",info),("private",None,None)]),patch.object(screen,"scan_uia",return_value=value):
            self.assertEqual(screen.capture_context(semantic=True),("private",None))
    def test_battery_budget(self):
        self.assertTrue(budget({"ac":True})["auto"])
        self.assertFalse(budget({"ac":False,"percent":15})["auto"])
        self.assertEqual(budget({"ac":False,"percent":15})["semantic_seconds"],60)
        self.assertFalse(budget({"ac":None})["auto"])
        self.assertIn("power",status())

if __name__=="__main__": unittest.main()
