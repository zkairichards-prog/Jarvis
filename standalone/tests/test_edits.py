import tempfile
import unittest
from pathlib import Path
from jarvis_app.actions import DraftActions
from jarvis_app.workspace import Workspace
from jarvis_app.agent import ToolSession

class EditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(dir=Path.cwd())
        self.root=Path(self.tmp.name)
        self.file=self.root/"example.py"; self.file.write_text("answer = 1\n",encoding="utf-8")
        self.actions=DraftActions(Workspace(self.root))
        self.actions.workspace_backup_root=lambda:self.root/"backups"
    def tearDown(self): self.tmp.cleanup()
    def test_review_approval_backup_and_readback(self):
        r=self.actions.propose_edit("example.py","answer = 1","answer = 42")
        key=r["proposal"]
        self.assertIn("+answer = 42",self.actions.diff(key))
        self.assertEqual(self.file.read_text(),"answer = 1\n")
        with self.assertRaises(PermissionError): self.actions.apply_edit(key)
        target,backup=self.actions.apply_edit(key,True)
        self.assertEqual(Path(target).read_text(),"answer = 42\n")
        self.assertEqual(Path(backup).read_text(),"answer = 1\n")
    def test_rollback_requires_review_and_refuses_later_changes(self):
        key=self.actions.propose_edit("example.py","1","2")["proposal"]
        self.actions.apply_edit(key,True)
        with self.assertRaises(PermissionError): self.actions.rollback(key)
        self.file.write_text("answer = 3\n")
        with self.assertRaises(PermissionError): self.actions.rollback(key,True)
        self.file.write_text("answer = 2\n")
        self.actions.rollback(key,True)
        self.assertEqual(self.file.read_text(),"answer = 1\n")

    def test_stale_ambiguous_invalid_and_escape(self):
        key=self.actions.propose_edit("example.py","1","2")["proposal"]
        self.file.write_text("answer = 3\n")
        with self.assertRaises(PermissionError): self.actions.apply_edit(key,True)
        for path,old,new in [("../x.py","a","b"),("example.py","missing","x"),
                              ("example.py","answer","(")]:
            with self.assertRaises((PermissionError,ValueError,SyntaxError,FileNotFoundError)):
                self.actions.propose_edit(path,old,new)
    def test_tool_scope_exposes_edit_only_for_selected_workspace(self):
        self.assertNotIn("propose_edit",ToolSession().names)
        s=ToolSession(self.root)
        self.assertIn("propose_edit",s.names)
        out=s.execute_batch([{"function":{"name":"propose_edit","arguments":{
            "path":"example.py","old":"1","new":"9"}}}],__import__("threading").Event())
        self.assertIn("awaiting user review",out[0][1])
        self.assertEqual(self.file.read_text(),"answer = 1\n")

class CheckTests(unittest.TestCase):
    def test_static_check_never_executes(self):
        from jarvis_app.checks import check_python,proposal_check
        self.assertTrue(check_python("raise RuntimeError('never execute')")["ok"])
        self.assertFalse(check_python("def broken(:")["ok"])
        self.assertIsNone(proposal_check({"path":"readme.md","text":"hello"})["ok"])
