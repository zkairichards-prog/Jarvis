import tempfile
import threading
import unittest
from pathlib import Path
from jarvis_app.verification import run_tests,snapshot

class VerificationTests(unittest.TestCase):
    def test_approval_and_cancel(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(PermissionError): run_tests(d)
            c=threading.Event(); c.set()
            with self.assertRaises(InterruptedError): run_tests(d,True,c)
    def test_real_unittest_in_copy_with_overlay(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d); (root/"tests").mkdir()
            (root/"value.py").write_text("VALUE = 1\n")
            (root/"tests/test_value.py").write_text("import unittest\nfrom value import VALUE\nclass Test(unittest.TestCase):\n def test_value(self): self.assertEqual(VALUE, 2)\n")
            result=run_tests(root,True,overlay={"value.py":"VALUE = 2\n"})
            # Isolated Python does not add cwd to sys.path automatically.
            self.assertTrue(result["verified"],result)
            self.assertEqual((root/"value.py").read_text(),"VALUE = 1\n")
    def test_failing_tests_reported(self):
        with tempfile.TemporaryDirectory(dir=Path.cwd()) as d:
            root=Path(d); (root/"tests").mkdir()
            (root/"tests/test_fail.py").write_text("import unittest\nclass Test(unittest.TestCase):\n def test_fail(self): self.fail('expected')\n")
            result=run_tests(root,True)
            self.assertFalse(result["verified"]); self.assertIn("expected",result["output"])
