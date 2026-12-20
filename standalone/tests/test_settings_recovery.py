import tempfile
import unittest
from jarvis_app.store import Store

class SettingsRecoveryTests(unittest.TestCase):
    def test_corrupt_settings_do_not_crash_or_destroy_data(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d)
            s.remember("Keep my fact")
            with s.db:
                s.db.executemany("INSERT INTO settings VALUES (?,?)",
                    [("model",""),("vision_model","qwen"),("screen","null"),("web_tools","[]")])
            self.assertEqual(s.get("model","qwen3:4b"),"qwen3:4b")
            self.assertEqual(s.get("vision_model","local"),"local")
            self.assertIs(s.get("screen",False),False)
            self.assertIs(s.get("web_tools",False),False)
            self.assertEqual(s.db.execute("SELECT value FROM settings WHERE key='model'").fetchone()[0],"")
            self.assertTrue(s.memories("fact"))
            s.set("model","qwen3:4b")
            self.assertEqual(s.get("model",""),"qwen3:4b")
            s.close()
    def test_valid_values_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            s=Store(d)
            for key,value in [("flag",True),("count",3),("list",["a"]),("model","custom")]:
                s.set(key,value); self.assertEqual(s.get(key,value),value)
            s.close()
