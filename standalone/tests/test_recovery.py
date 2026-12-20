import threading
import unittest
from jarvis_app.recovery import classify,read_with_retry,hint

class RecoveryTests(unittest.TestCase):
    def test_transient_read_retries_once(self):
        calls=[]
        def read():
            calls.append(1)
            if len(calls)==1: raise TimeoutError("timed out")
            return "ok"
        self.assertEqual(read_with_retry(read,threading.Event(),lambda _:False),"ok")
        self.assertEqual(len(calls),2)
    def test_permission_and_stale_never_retry(self):
        for err,kind in [(PermissionError(),"permission"),(FileNotFoundError(),"stale")]:
            calls=[]
            def read(): calls.append(1); raise err
            with self.assertRaises(type(err)): read_with_retry(read,threading.Event(),lambda _:False)
            self.assertEqual(len(calls),1); self.assertEqual(classify(err),kind)
            self.assertTrue(hint(kind))
    def test_cancel_prevents_retry(self):
        c=threading.Event(); calls=[]
        def read(): calls.append(1); raise TimeoutError()
        def wait(_): c.set(); return True
        with self.assertRaises(InterruptedError): read_with_retry(read,c,wait)
        self.assertEqual(len(calls),1)
