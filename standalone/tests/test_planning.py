import tempfile
import unittest
from jarvis_app.planning import plan
from jarvis_app.store import Store

class PlanningTests(unittest.TestCase):
    def test_scope_controls_plan(self):
        p=plan("Write a summary",workspace=True)
        self.assertIn("explicit user review",p.prompt())
        self.assertNotIn("public source",p.prompt())
        self.assertNotIn("new-file",plan("Write a summary").prompt())
        with self.assertRaises(ValueError): plan("")
    def test_activity_survives_restart(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); j=s.enqueue("Read"); s.event(j,"progress","Read verified"); s.close()
            s=Store(d); self.assertEqual(s.events(j)[0]["detail"],"Read verified"); s.close()
