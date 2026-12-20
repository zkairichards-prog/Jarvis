import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from jarvis_app.lifecycle import Instance,emergency_log

class StartupTests(unittest.TestCase):
    def test_recovery_profile_does_not_lock_normal_profile(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            a=Instance(root,namespace="Desktop")
            b=Instance(root/"recovery",namespace="Recovery")
            c=Instance(root/"recovery",namespace="Recovery")
            try:
                self.assertFalse(a.already); self.assertFalse(b.already); self.assertTrue(c.already)
            finally: c.close(); b.close(); a.close()
    def test_emergency_log_when_normal_logging_unavailable(self):
        with tempfile.TemporaryDirectory() as d, patch("jarvis_app.lifecycle.data_root",return_value=Path(d)):
            emergency_log("fixture startup")
            self.assertIn("fixture startup",(Path(d)/"startup-emergency.log").read_text())
