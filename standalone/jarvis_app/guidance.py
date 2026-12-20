"""Non-invasive guidance displayed inside JARVIS."""
class Guidance:
    def __init__(self): self.steps=[]; self.index=0
    def start(self,text):
        self.steps=[s.strip(" -•\t")[:300] for s in text.splitlines() if s.strip()][:30]
        self.index=0
    def current(self):
        return self.steps[self.index] if self.index<len(self.steps) else None
    def advance(self):
        if self.index<len(self.steps): self.index+=1
        return self.current()
    def stop(self): self.steps=[]; self.index=0
