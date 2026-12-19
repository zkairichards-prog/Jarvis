"""Paired pure-function fixture suite. No model, microphone or desktop claims."""
import json
import statistics
import tempfile
import time
import threading
from jarvis_app.screen import meaning,safe_text
from jarvis_app.focus import Focus
from jarvis_app.resources import budget
from jarvis_app.recovery import classify
from jarvis_app.store import Store
from jarvis_app.agent import calculate

def main():
    def focus():
        f=Focus(); f.start(25,"Read",200000)
        f.check("Steam","",["Steam"],200001)
        assert f.check("Steam","",["Steam"],200021)==("drift","Steam")
    cases=[
      ("status error",lambda:assert_equal(meaning("Build failed"),"error")),
      ("status complete",lambda:assert_equal(meaning("All tests passed"),"complete")),
      ("redact",lambda:assert_equal("abc" in safe_text("password: abc\ntest@example.com"),False)),
      ("focus",focus),
      ("power",lambda:assert_equal(budget({"ac":False,"percent":10})["auto"],False)),
      ("recovery",lambda:assert_equal(classify(FileNotFoundError()),"stale")),
      ("arithmetic",lambda:assert_equal(calculate("6*7"),42)),
    ]
    results=[]
    for name,fn in cases:
        times=[]; errors=0
        for _ in range(100):
            start=time.perf_counter_ns()
            try: fn()
            except Exception: errors+=1
            times.append((time.perf_counter_ns()-start)/1e6)
        times.sort()
        results.append({"name":name,"runs":100,"errors":errors,"p50_ms":statistics.median(times),"p95_ms":times[94]})
    print(json.dumps({"scope":"standalone pure function fixtures; not end-to-end","results":results},indent=2))
    if any(r["errors"] for r in results): raise SystemExit(1)

def assert_equal(a,b):
    assert a==b,(a,b)
if __name__=="__main__": main()
