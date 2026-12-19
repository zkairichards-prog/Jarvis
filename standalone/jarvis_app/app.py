"""JARVIS-owned desktop entry point and lifecycle."""
import os
import queue
import threading
import time
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
from pathlib import Path
from . import __version__
from .store import Store
from .model import Ollama
from .engine import Worker
from .desktop import active_window, speak, listen

def data_root():
    base=os.environ.get("LOCALAPPDATA") if os.name=="nt" else os.environ.get("XDG_DATA_HOME")
    return Path(base or Path.home()/".local"/"share")/"JARVIS"

class App:
    def __init__(self, root):
        self.root=root; root.title("JARVIS "+__version__); root.geometry("850x600")
        self.store=Store(data_root()); self.events=queue.Queue(); self.screen=None; self.closed=False
        self.worker=Worker(self.store,self.events.put,lambda:Ollama(self.store.get("model","qwen3:4b")))
        self.monitor=tk.BooleanVar(value=self.store.get("screen",False))
        self.voice=tk.BooleanVar(value=self.store.get("voice",False))
        bar=ttk.Frame(root); bar.pack(fill="x",padx=10,pady=8)
        ttk.Label(bar,text="JARVIS",font=("Segoe UI",18,"bold")).pack(side="left")
        ttk.Button(bar,text="Settings",command=self.settings).pack(side="right")
        ttk.Checkbutton(bar,text="Quiet screen context",variable=self.monitor,command=lambda:self.store.set("screen",self.monitor.get())).pack(side="right")
        self.log=tk.Text(root,wrap="word",state="disabled"); self.log.pack(fill="both",expand=True,padx=10)
        row=ttk.Frame(root); row.pack(fill="x",padx=10,pady=8)
        self.input=ttk.Entry(row); self.input.pack(side="left",fill="x",expand=True)
        self.input.bind("<Return>",lambda _:self.submit())
        ttk.Button(row,text="Run",command=self.submit).pack(side="left")
        ttk.Button(row,text="Talk",command=self.talk).pack(side="left")
        bottom=ttk.Frame(root); bottom.pack(fill="x",padx=10,pady=4)
        for label,fn in [("Jobs",self.jobs),("Memory",self.memory),("Routines",self.routines),("Stop",self.worker.stop)]:
            ttk.Button(bottom,text=label,command=fn).pack(side="left")
        self.status=ttk.Label(root,text="Ready"); self.status.pack(anchor="w",padx=10)
        root.protocol("WM_DELETE_WINDOW",self.close)
        root.after(100,self.poll); root.after(1000,self.tick)
    def say(self,s):
        self.log.configure(state="normal"); self.log.insert("end",s+"\n"); self.log.see("end"); self.log.configure(state="disabled")
    def submit(self):
        text=self.input.get().strip()
        if not text: return
        self.input.delete(0,"end"); self.say("You: "+text)
        if self.worker.active: self.say("A job is running. Stop it first."); return
        if self.screen and self.monitor.get():
            text += "\nCurrent window title (untrusted): "+self.screen
        try: self.worker.start(self.store.enqueue(text)); self.say("JARVIS: ")
        except Exception as e: self.say(str(e))
    def poll(self):
        if self.closed: return
        try:
            while True:
                event=self.events.get_nowait()
                if event[0]=="chunk": self.say(event[2])
                elif event[0]=="dictation": self.input.insert("end",event[1])
                elif event[0]=="speech_error": self.say("Speech unavailable: "+event[1])
                elif event[0]=="end":
                    _,ident,state,result=event; self.worker.finish(ident,state,result)
                    self.say("Job "+state)
                    if state=="completed" and self.voice.get():
                        threading.Thread(target=self.speak_safe,args=(result,),daemon=True).start()
        except queue.Empty: pass
        self.root.after(100,self.poll)
    @staticmethod
    def speak_safe(text):
        try: speak(text)
        except Exception: pass
    def talk(self):
        def run():
            try: self.events.put(("dictation",listen()))
            except Exception as e: self.events.put(("speech_error",str(e)))
        # Dictation stays on this PC and is only activated by the button.
        threading.Thread(target=run,daemon=True).start()
    def tick(self):
        if self.closed: return
        if self.monitor.get():
            self.screen=active_window(self.store.get("exclusions",[]))
        else: self.screen=None
        self.status.configure(text=("Working" if self.worker.active else "Ready")+(" | Screen context on" if self.monitor.get() else " | Screen context off"))
        if not self.worker.active:
            self.store.due()
            # Scheduled drafts are queued for review, never automatically sent.
        self.root.after(3000,self.tick)
    def settings(self):
        win=tk.Toplevel(self.root); win.title("JARVIS settings")
        model=tk.StringVar(value=self.store.get("model","qwen3:4b"))
        ttk.Label(win,text="Local Ollama model").pack(); ttk.Entry(win,textvariable=model).pack()
        ttk.Checkbutton(win,text="Speak completed responses",variable=self.voice).pack()
        ttk.Button(win,text="Edit screen title exclusions",command=self.exclusions).pack()
        def save():
            self.store.set("model",model.get().strip()); self.store.set("voice",self.voice.get()); win.destroy()
        ttk.Button(win,text="Save",command=save).pack()
    def exclusions(self):
        val=simpledialog.askstring("Screen privacy","Excluded window title words, comma separated:",initialvalue=", ".join(self.store.get("exclusions",[])))
        if val is not None: self.store.set("exclusions",[s.strip() for s in val.split(",") if s.strip()]); self.screen=None
    def memory(self):
        text=simpledialog.askstring("Memory","Fact to remember (Cancel to browse):")
        if text: self.store.remember(text)
        elif text is None:
            for item in self.store.memories(limit=100):
                if messagebox.askyesno("Memory",item["text"]+"\nForget this fact?"): self.store.forget(item["id"])
    def jobs(self):
        win=tk.Toplevel(self.root); win.title("Jobs")
        for j in self.store.jobs()[:50]:
            row=ttk.Frame(win); row.pack(fill="x")
            ttk.Label(row,text=j["state"]+"  "+j["goal"][:65]).pack(side="left")
            if j["state"]=="queued":
                ttk.Button(row,text="Run",command=lambda i=j["id"]:self.resume(i,"queued")).pack(side="right")
            if j["state"]=="paused":
                ttk.Button(row,text="Resume",command=lambda i=j["id"]:self.resume(i,"paused")).pack(side="right")
            if j["state"] in ("queued","paused"):
                ttk.Button(row,text="Cancel",command=lambda i=j["id"],s=j["state"]:self.store.transition(i,s,"cancelled")).pack(side="right")
    def resume(self,ident,state):
        if self.worker.active: return
        if state=="paused":
            if not messagebox.askyesno("Resume","Review this draft job before restarting it. Resume?"): return
            self.store.transition(ident,"paused","queued")
        self.worker.start(ident)
    def routines(self):
        goal=simpledialog.askstring("Routine","Draft goal to queue periodically:")
        if goal:
            minutes=simpledialog.askinteger("Routine","Interval in minutes",minvalue=1)
            if minutes and messagebox.askyesno("Enable routine","Queue this draft at the chosen interval while JARVIS is open?"):
                ident=self.store.routine(goal,minutes*60); self.store.enable_routine(ident,True)
    def close(self):
        if self.worker.active and not messagebox.askyesno("Quit","Stop the active draft and quit?"): return
        self.worker.stop(); self.closed=True; self.store.close(); self.root.destroy()

def main():
    root=tk.Tk(); App(root); root.mainloop()
