"""Bounded local jobs. All database operations occur on the UI thread."""
import threading
from .policy import CORE, requires_approval

class Worker:
    def __init__(self, store, emit, model_factory):
        self.store=store; self.emit=emit; self.model_factory=model_factory
        self.cancel=threading.Event(); self.active=None
    def start(self, ident):
        if self.active: raise RuntimeError("A job is already running")
        job=next(j for j in self.store.jobs() if j["id"]==ident)
        if not self.store.transition(ident,"queued","running","Generating local draft"):
            raise ValueError("Job is not queued")
        self.active=ident; self.cancel.clear()
        memory=self.store.memories(job["goal"])
        model=self.model_factory()
        messages=[{"role":"system","content":CORE+"\nProduce a draft only. No tools or external actions.\nRelevant approved facts: "+str([m["text"] for m in memory])},
                  {"role":"user","content":job["goal"]}]
        def run():
            out=[]
            try:
                for chunk in model.stream(messages,self.cancel):
                    out.append(chunk); self.emit(("chunk",ident,chunk))
                self.emit(("end",ident,"paused" if self.cancel.is_set() else "completed","".join(out)))
            except Exception as e: self.emit(("end",ident,"failed",str(e)))
        threading.Thread(target=run,daemon=True).start()
    def stop(self): self.cancel.set()
    def finish(self, ident, state, result):
        if ident != self.active: return
        self.store.transition(ident,"running",state,"Draft generation ended",result)
        self.active=None
