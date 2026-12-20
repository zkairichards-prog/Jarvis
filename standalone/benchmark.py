"""Local synthetic implementation benchmarks, no model or network calls."""
import json
import os
import statistics
import tempfile
import time
import tracemalloc
from jarvis_app.store import Store

def measure(fn,n=100):
    values=[]
    for _ in range(n):
        t=time.perf_counter_ns(); fn(); values.append((time.perf_counter_ns()-t)/1e6)
    values.sort()
    return {"n":n,"p50_ms":statistics.median(values),"p95_ms":values[int(.95*(n-1))]}

def main():
    tracemalloc.start()
    with tempfile.TemporaryDirectory() as d:
        s=Store(d)
        for i in range(800): s.remember(f"project {i} blue sample")
        def cold():
            s._memory_cache.clear(); s.memories("blue project")
        cold_result=measure(cold,30)
        s.memories("blue project")
        warm_result=measure(lambda:s.memories("blue project"))
        _,peak=tracemalloc.get_traced_memory()
        s.close()
    print(json.dumps({"scope":"synthetic SQLite memory retrieval, same implementation cold vs cached; not end-to-end inference",
       "platform":os.name,"cold":cold_result,"cached":warm_result,"python_peak_bytes":peak},indent=2))
if __name__=="__main__": main()
