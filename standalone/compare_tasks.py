"""Live optional model task runner. Sends only fixed synthetic prompts to local Ollama.
Run explicitly when Ollama is available. No hosted API or user files are used.
"""
import argparse
import json
import statistics
import threading
import time
from jarvis_app.model import Ollama
from jarvis_app.agent import calculate

TASKS=[
 ("arithmetic","Calculate 17 times 23. Reply with the number only.","391"),
 ("reasoning","A box has 3 red and 2 blue balls. How many balls total? Reply with the number only.","5"),
 ("format","Return exactly the word ORBIT.","ORBIT"),
 ("context","Remember the code AZURE. Reply with only the code.","AZURE"),
]

def run(model,repeats):
    rows=[]
    for name,prompt,expected in TASKS:
        times=[]; correct=0; errors=[]
        for _ in range(repeats):
            start=time.perf_counter()
            try:
                answer="".join(model.stream([{"role":"user","content":prompt}],threading.Event())).strip()
                correct+=answer==expected
            except Exception as e: errors.append(type(e).__name__+": "+str(e))
            times.append((time.perf_counter()-start)*1000)
        times.sort()
        rows.append({"task":name,"runs":repeats,"correct":correct,"errors":errors,
                     "p50_ms":statistics.median(times),"p95_ms":times[min(len(times)-1,int(.95*len(times)))]})
    return rows

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--model",required=True)
    p.add_argument("--repeats",type=int,default=3,choices=range(1,21))
    p.add_argument("--run-local",action="store_true",required=True)
    args=p.parse_args()
    print(json.dumps({"scope":"standalone local model text generation only; exact-match synthetic tasks",
                      "model":args.model,"results":run(Ollama(args.model),args.repeats)},indent=2))
