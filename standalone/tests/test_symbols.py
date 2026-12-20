import tempfile
import unittest
from pathlib import Path
from jarvis_app.workspace import Workspace
from jarvis_app.symbols import navigate
from jarvis_app.agent import ToolSession

class SymbolTests(unittest.TestCase):
    def test_navigation_without_importing_and_scope(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d)
            (root/"module.py").write_text("raise RuntimeError('never import')\nclass Widget:\n    def render(self):\n        return self.render()\n",encoding="utf-8")
            (root/"secret.py").write_text("def render(): pass\n",encoding="utf-8")
            ws=Workspace(root)
            self.assertEqual(navigate(ws,"render")[0]["line"],3)
            self.assertEqual(navigate(ws,"render",True)[0]["line"],4)
            self.assertIn("find_definition",ToolSession(root).names)
            with self.assertRaises(ValueError): navigate(ws,"../render")
    def test_invalid_source_does_not_abort_search(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d)
            (root/"bad.py").write_text("def broken(:")
            (root/"ok.py").write_text("def work(): pass")
            self.assertEqual(navigate(Workspace(root),"work")[0]["path"],"ok.py")
