import tempfile
import unittest
from pathlib import Path
from jarvis_app.store import Store
from jarvis_app.policy import allowed_file, action_id, requires_approval
from jarvis_app.tools import write_new, read_text

class CoreTests(unittest.TestCase):
    def test_restart_and_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); j=s.enqueue("draft")
            self.assertTrue(s.transition(j,"queued","running","step 1"))
            s.intent("action",j,"send"); s.close()
            s=Store(d)
            self.assertEqual(s.jobs()[0]["state"],"paused")
            self.assertEqual(s.db.execute("SELECT state FROM ledger").fetchone()[0],"uncertain")
            with self.assertRaises(ValueError): s.intent("action",j,"send")
            s.close()
    def test_memory_scope(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); i=s.remember("blue project")
            s.remember("secret project","private")
            self.assertEqual(len(s.memories("project")),1)
            s.forget(i); self.assertEqual(s.memories("blue"),[]); s.close()
    def test_routine_dedup(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); i=s.routine("draft",60,now=100); s.enable_routine(i,True,now=100)
            self.assertEqual(len(s.due(160)),1); self.assertEqual(s.due(160),[]); s.close()
    def test_files(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(PermissionError): allowed_file(d,"../outside")
            with self.assertRaises(PermissionError): write_new(d,"a.txt","hello")
            write_new(d,"a.txt","hello",True)
            self.assertEqual(read_text(d,"a.txt"),"hello")
            with self.assertRaises(FileExistsError): write_new(d,"a.txt","again",True)
    def test_policy(self):
        self.assertTrue(requires_approval("send"))
        self.assertTrue(requires_approval("delete"))
        self.assertFalse(requires_approval("read"))
        self.assertEqual(action_id("1","send",{"a":1}),action_id("1","send",{"a":1}))
if __name__=="__main__": unittest.main()
