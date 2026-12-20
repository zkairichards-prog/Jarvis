import tempfile
import unittest
from jarvis_app.store import Store
from jarvis_app.commitments import Commitments

class CommitmentTests(unittest.TestCase):
    def test_due_once_and_complete_across_restart(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d); c=Commitments(s); key=c.add("Review project",100)
            self.assertEqual(c.due(99),[])
            self.assertEqual(c.due(100)[0]["id"],key)
            s.close(); s=Store(d); c=Commitments(s)
            self.assertEqual(c.due(200),[])
            c.complete(key); self.assertEqual(c.list()[0]["state"],"done"); s.close()
