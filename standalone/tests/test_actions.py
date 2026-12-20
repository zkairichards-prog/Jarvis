import tempfile
import threading
import unittest
from pathlib import Path
from jarvis_app.actions import DraftActions
from jarvis_app.workspace import Workspace
from jarvis_app.agent import ToolSession,run_agent
from jarvis_app.store import Store
from jarvis_app.policy import requires_approval

class ActionTests(unittest.TestCase):
    def test_proposal_requires_approval_and_never_overwrites(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            a=DraftActions(Workspace(d)); p=a.propose("report.txt","Hello\nWorld")
            target=Path(d)/"report.txt"
            self.assertFalse(target.exists())
            with self.assertRaises(PermissionError): a.apply(p["proposal"])
            a.apply(p["proposal"],True)
            self.assertEqual(target.read_text(),"Hello\nWorld")
            with self.assertRaises((PermissionError,FileExistsError)): a.apply(p["proposal"],True)

    def test_paths_and_sensitive_names_rejected(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            a=DraftActions(Workspace(d))
            for path in ["../outside.txt","secret.txt",".env","folder/file.txt","C:\\file.txt"]:
                with self.assertRaises((PermissionError,ValueError)): a.propose(path,"x")

    def test_agent_proposes_without_writing(self):
        class Model:
            def __init__(self): self.n=0
            def capabilities(self): return ["tools"]
            def tool_turn(self,messages,tools,cancel):
                self.n+=1
                if self.n==1: return {"tool_calls":[{"function":{"name":"propose_file","arguments":{"path":"notes.txt","text":"Draft"}}}]}
                assert "awaiting user review" in messages[-1]["content"]
                return {"content":"Review the proposed file."}
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            session=ToolSession(d)
            answer="".join(run_agent(Model(),[{"role":"system","content":"test"},{"role":"user","content":"Draft notes"}],
                threading.Event(),session,lambda _:None))
            self.assertIn("Review",answer); self.assertFalse((Path(d)/"notes.txt").exists())
            self.assertEqual(len(session.actions.proposals),1)

    def test_ledger_rejects_duplicate_and_recovers_uncertain(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            s=Store(d); s.intent("key","job","create"); s.close(); s=Store(d)
            with self.assertRaises(ValueError): s.intent("key","job","create")
            self.assertEqual(s.db.execute("SELECT state FROM ledger").fetchone()[0],"uncertain")
            self.assertTrue(requires_approval("send")); s.close()
