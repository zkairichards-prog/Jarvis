"""Opt-in timed focus sessions and local reminders. No screen narration."""
import re
import time
from urllib.parse import urlsplit

DEFAULTS=("youtube.com","reddit.com","twitch.tv","Steam","Netflix","TikTok")

def distraction(app,title,entries=DEFAULTS,origin=""):
    if not app or app.casefold() in {"jarvis.exe","python.exe","pythonw.exe"}: return None
    host=(urlsplit(origin).hostname or "").casefold() if origin else ""
    for item in entries:
        e=item.strip().casefold()
        if not e: continue
        if "." in e and re.fullmatch(r"[a-z0-9.-]+",e):
            if host and (host==e or host.endswith("."+e)): return item
        elif e in app.casefold() or re.search(r"(?<!\w)"+re.escape(e)+r"(?!\w)",title.casefold()):
            return item
    return None

class Focus:
    def __init__(self): self.until=0; self.task=""; self.hit=None; self.streak=0; self.last=0
    def start(self,minutes,task="",now=None):
        now=time.time() if now is None else now
        self.until=now+min(240,max(5,int(minutes)))*60
        self.task=task[:120]; self.hit=None; self.streak=0; self.last=0
    def stop(self): self.until=0
    def check(self,app,title,entries=DEFAULTS,now=None):
        now=time.time() if now is None else now
        if not self.until: return None
        if now>=self.until: self.stop(); return ("finished",self.task)
        hit=distraction(app,title,entries)
        if not hit: self.hit=None; self.streak=0; return None
        self.streak=self.streak+1 if hit==self.hit else 1; self.hit=hit
        if self.streak>=2 and now-self.last>=180:
            self.last=now; return ("drift",hit)
        return None
