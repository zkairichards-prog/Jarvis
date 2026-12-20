import tempfile
import unittest
from pathlib import Path
from jarvis_app.workspace import Workspace
from jarvis_app.agent import ToolSession

class PageTests(unittest.TestCase):
    def test_numbered_read_redacts_and_paginates(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            p=Path(d)
            (p/"code.py").write_text("a = 1\npassword = 'hidden'\nb = 3\n",encoding="utf-8")
            ws=Workspace(p)
            page=ws.read_lines("code.py",2,1)
            self.assertEqual(page["lines"],[{"line":2,"text":"[redacted]"}])
            self.assertEqual(page["next_line"],3)
            self.assertIsNone(ws.read_lines("code.py",3,1)["next_line"])
            self.assertIn("read_file_page",ToolSession(p).names)
            with self.assertRaises(ValueError): ws.read_lines("code.py",0,1)
            with self.assertRaises(PermissionError): ws.read_lines("../code.py")
