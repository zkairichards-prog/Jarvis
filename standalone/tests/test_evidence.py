import tempfile
import unittest
from pathlib import Path
from jarvis_app.evidence import excerpts
from jarvis_app.workspace import Workspace
from jarvis_app.agent import ToolSession

class EvidenceTests(unittest.TestCase):
    def test_relevant_lines_and_sensitive_files(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d)
            (root/"main.py").write_text("def calculate_total(items):\n    return sum(items)\n")
            (root/"secret.txt").write_text("calculate_total confidential")
            result=excerpts(Workspace(root),"calculate_total")
            self.assertEqual(result[0]["path"],"main.py")
            self.assertIn("calculate_total",result[0]["text"])
            self.assertNotIn("secret.txt",str(result))
            self.assertIn("inspect_symbols",ToolSession(root).names)
            self.assertNotIn("inspect_symbols",ToolSession().names)
    def test_empty_query_rejected(self):
        with self.assertRaises(ValueError): excerpts(None,"")

class OverlayTests(unittest.TestCase):
    def test_combined_preview_and_conflicts(self):
        from jarvis_app.actions import DraftActions
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d); (root/"a.py").write_bytes(b"a=1\n"); (root/"b.py").write_bytes(b"b=1\n")
            a=DraftActions(Workspace(root))
            a.propose_edit("a.py","1","2"); a.propose_edit("b.py","1","3")
            self.assertEqual(a.preview_overlay(),{"a.py":"a=2\n","b.py":"b=3\n"})
            a.propose_edit("a.py","1","4")
            with self.assertRaises(ValueError): a.preview_overlay()
