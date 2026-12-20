import io
import json
import tempfile
import threading
import unittest
from unittest.mock import patch
from jarvis_app.agent import ToolSession,run_agent
from jarvis_app.control import operate
from jarvis_app.focus import Focus,distraction
from jarvis_app.guidance import Guidance
from jarvis_app.knowledge import Encyclopedia
from jarvis_app.skills import validate,relevant
from jarvis_app.store import Store

class DailyTests(unittest.TestCase):
    def test_conversation_persists_and_clears(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); s.record_turn("What is the project?","Project Blue"); s.close()
            s=Store(d); self.assertEqual(s.conversation()[1]["content"],"Project Blue")
            s.clear_conversation(); self.assertEqual(s.conversation(),[]); s.close()

    def test_reminder_once_after_restart(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); ident=s.remind("Practice",100); s.close()
            s=Store(d); self.assertEqual(s.claim_reminders(99),[])
            self.assertEqual(s.claim_reminders(100)[0]["id"],ident)
            self.assertEqual(s.claim_reminders(200),[]); s.close()

    def test_skills_edit_delete_and_relevance(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); i=s.save_skill("Export","Export reports","Open the report")
            self.assertEqual(relevant(s.skills(),"export report")[0]["id"],i)
            s.save_skill("Export","Export reports","Review the report",i)
            self.assertEqual(s.skills()[0]["steps"],"Review the report")
            s.delete_skill(i); self.assertEqual(s.skills(),[]); s.close()
        with self.assertRaises(ValueError): validate("x","y","password=abc")

    def test_focus_streak_and_cooldown(self):
        f=Focus(); f.start(5,"Read",now=1000)
        self.assertIsNone(f.check("Steam","",["Steam"],now=1001))
        self.assertEqual(f.check("Steam","",["Steam"],now=1021),("drift","Steam"))
        self.assertIsNone(f.check("Steam","",["Steam"],now=1041))
        self.assertEqual(f.check("Steam","",["Steam"],now=1300),("finished","Read"))
        self.assertIsNone(distraction("browser","youtube.com",["youtube.com"],"https://evil.test"))

    def test_guidance(self):
        g=Guidance(); g.start("Open\nReview")
        self.assertEqual(g.current(),"Open"); self.assertEqual(g.advance(),"Review")
        self.assertIsNone(g.advance()); g.stop()

    def test_web_adapter_and_scope(self):
        class HTTP:
            def open(self,req,timeout):
                if "list=search" in req.full_url:
                    return io.BytesIO(b'{"query":{"search":[{"title":"Example","pageid":12}]}}')
                return io.BytesIO(b'{"query":{"pages":[{"title":"Example","extract":"Evidence"}]}}')
        web=Encyclopedia(HTTP())
        self.assertEqual(web.search("Example")[0]["pageid"],12)
        self.assertEqual(web.read("12")["text"],"Evidence")
        with self.assertRaises(ValueError): web.read("../secret")
        session=ToolSession(web=web)
        self.assertIn("web_search",session.names)
        self.assertNotIn("web_search",ToolSession().names)
        out=session.execute_batch([{"function":{"name":"web_read","arguments":{"pageid":"12"}}}],threading.Event())
        self.assertIn("Evidence",out[0][1])

    def test_desktop_stale_and_unsupported_blocked(self):
        info={"hwnd":1,"pid":2,"process":"notepad.exe"}
        with self.assertRaises(PermissionError):
            operate(expected=(1,2,"old"),details=lambda:("ok","new",info),runner=lambda *a,**k:self.fail())
        with self.assertRaises(PermissionError):
            operate(details=lambda:("ok","Bank",dict(info,process="bank.exe")),runner=lambda *a,**k:self.fail())

    def test_desktop_fill_full_value_and_recheck(self):
        info={"hwnd":1,"pid":2,"process":"notepad.exe"}
        calls=[]
        class R: stdout='{"verified":true}'
        def run(script,**kwargs):
            calls.append(json.loads(kwargs["input"])); return R()
        value="long\n"*1000
        _,r=operate("fill","Document","ControlType.Edit",value,(1,2,"Note"),
                    details=lambda:("ok","Note",info),runner=run)
        self.assertTrue(r["verified"]); self.assertEqual(calls[0]["text"],value)
        with self.assertRaises(PermissionError):
            operate("fill","Password","ControlType.Button",details=lambda:("ok","Note",info))

if __name__=="__main__": unittest.main()
