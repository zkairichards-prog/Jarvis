import threading
import unittest
from unittest.mock import patch
from jarvis_app.agent import run_agent,ToolSession
from jarvis_app.providers import configured_model

class AgentRoutingTests(unittest.TestCase):
    def test_routing_setting_is_explicit(self):
        self.assertFalse(configured_model({}).allow_tool_fallback)
        self.assertTrue(configured_model({"tool_fallback":True}).allow_tool_fallback)
    def test_route_reports_selected_model(self):
        class Model:
            model="small"; fast_answers=False; allow_tool_fallback=True
            def capabilities(self): return ["completion"]
        class Routed:
            def capabilities(self): return ["completion","tools"]
            def tool_turn(self,*args): return {"content":"Verified response"}
        messages=[]
        with patch("jarvis_app.routing.select_local",return_value=(Routed(),"local-tools")):
            session=ToolSession(); session.workspace=object()
            result=list(run_agent(Model(),[{"role":"system","content":"test"}],threading.Event(),session,messages.append))
        self.assertEqual(result,["Verified response"])
        self.assertTrue(any("local-tools" in m for m in messages))
