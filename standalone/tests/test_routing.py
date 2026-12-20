import unittest
from jarvis_app.routing import select_local
from jarvis_app.model import ModelError

class RoutingTests(unittest.TestCase):
    def test_no_implicit_fallback(self):
        class Model:
            def __init__(self,tag): self.tag=tag
            def capabilities(self): return ["completion"] if self.tag=="small" else ["completion","tools"]
            def models(self): return ["small","tools"]
        with self.assertRaises(ModelError): select_local("small",("tools",),factory=Model)
        model,tag=select_local("small",("tools",),True,Model)
        self.assertEqual(tag,"tools")
    def test_remote_failure_never_selected(self):
        class Model:
            def __init__(self,tag): self.tag=tag
            def capabilities(self):
                if self.tag=="remote": raise ModelError("remote")
                return ["completion"]
            def models(self): return ["remote"]
        with self.assertRaises(ModelError): select_local("local",("vision",),True,Model)
