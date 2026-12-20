"""Original desktop command center, background queue, and opt-in Windows integration."""
import logging
import os
import queue
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
from . import __version__
from .appearance import BG,SIDE,PANEL,FIELD,BORDER,TEXT,MUTED,CYAN,GREEN,WARN,RED,FONT,style,frame,label,button,textbox,CoreDisplay
from .commands import parse_command,list_workspace
from .desktop import speak,listen,launch_app,APPS
from .engine import Worker
from .lifecycle import data_root,startup_enabled,set_startup,window_geometry
from .hotkeys import Hotkeys
from .model import Ollama
from .providers import configured_model
from .voice import Speech, WakeListener
from .store import Store
from .tray import Tray
from .tools import read_text,write_new
from .agent import ToolSession
from .workspace import Workspace
from .screen import capture_context
from .resources import power_status,budget,status

class App:
    def __init__(self, root, store=None, tray_enabled=True, model_factory=None, auto_tick=True):
        self.root=root
        root.title("JARVIS — Command Center")
        w,h,x,y=window_geometry(root)
        root.geometry(f"{w}x{h}+{x}+{y}"); root.minsize(min(w,820),min(h,560))
        style(root)
        self.store=store or Store(data_root())
        from .commitments import Commitments
        self.commitments=Commitments(self.store)
        self.events=queue.Queue(); self.closed=False
        self.speech=Speech()
        self.wake=WakeListener(self.events.put)
        self.wake_enabled=tk.BooleanVar(value=False)
        self.watch=None; self.watch_pending=False; self.watch_next=0
        from .focus import Focus
        from .guidance import Guidance
        self.focus=Focus(); self.guidance=Guidance(); self.next_focus=0
        self.worker=Worker(self.store,self.events.put,model_factory or (lambda:configured_model({k:self.store.get(k,d) for k,d in {"provider":"local","model":"qwen3:4b","fast_answers":False,"hosted_model":"gpt-4.1-mini","hosted_context":False,"tool_fallback":False}.items()})))
        self.model_factory=model_factory
        self.agent_mode=tk.BooleanVar(value=False)
        self.web_enabled=tk.BooleanVar(value=bool(self.store.get("web_tools",False)))
        self.semantic=tk.BooleanVar(value=bool(self.store.get("semantic_screen",False)))
        self.battery_guard=tk.BooleanVar(value=bool(self.store.get("battery_guard",True)))
        self.screen_interval=tk.StringVar(value=str(self.store.get("screen_interval",3)))
        self.power=power_status(); self.last_power=0; self.last_semantic=0; self.next_screen=0
        self.monitor=tk.BooleanVar(value=bool(self.store.get("screen",False)))
        self.voice=tk.BooleanVar(value=bool(self.store.get("voice",False)))
        self.background=tk.BooleanVar(value=bool(self.store.get("background",True)))
        self.autorun=tk.BooleanVar(value=bool(self.store.get("autorun",False)))
        self.motion=tk.BooleanVar(value=bool(self.store.get("motion",True)))
        self.fast=tk.BooleanVar(value=bool(self.store.get("fast_answers",False)))
        self.screen=None; self.screen_generation=0; self.screen_at=0; self.screen_refreshing=False
        self.history=self.store.conversation(); self.manual_queue=[]; self.task_scopes={}; self.current_scoped=False; self.current_result=""; self.last_checkpoint=0
        self.current_chat=None; self.dictating=False; self.speaking=False
        self.model_status="Ollama · checking"; self.probing=False; self.model_generation=0
        self.pending_context=""; self.pending_image=None; self.pending_name=None; self.pending_model=None; self.pending_workspace=None
        self.page=""; self.pages={}; self.nav_buttons={}; self.tray=Tray(self.events.put); self.hotkeys=Hotkeys(self.events.put)
        self.hotkey_status=tk.StringVar(value="Global shortcuts unavailable")
        self.last_error=None; self.focus_active=False
        self.status_var=tk.StringVar(value="Idle")
        self.screen_var=tk.StringVar(value="Screen context off")
        self.model_var=tk.StringVar(value=self.model_status)
        self._layout()
        self.show("Command")
        root.protocol("WM_DELETE_WINDOW",self.close_window)
        root.bind("<Control-Return>",lambda _:self.submit())
        root.bind("<Control-Shift-X>",lambda _:self.stop())
        root.report_callback_exception=self.callback_error
        if tray_enabled and os.name=="nt":
            self.tray.start(); self.hotkeys.start()
        if auto_tick:
            root.after(80,self.poll); root.after(100,self.tick); root.after(200,self.probe_models)
        logging.info("Command center initialized, version %s",__version__)

    def callback_error(self,kind,value,tb):
        logging.error("UI callback failed",exc_info=(kind,value,tb))
        self.status_var.set("An action failed. Open Settings for diagnostics.")
        self.last_error=str(value)

    def _layout(self):
        self.root.grid_columnconfigure(1,weight=1); self.root.grid_rowconfigure(0,weight=1)
        sidebar=frame(self.root,SIDE,width=208)
        sidebar.grid(row=0,column=0,sticky="ns"); sidebar.grid_propagate(False)
        brand=frame(sidebar,SIDE); brand.pack(fill="x",padx=20,pady=(22,5))
        label(brand,"J A R V I S",SIDE,CYAN,20,"bold").pack(anchor="w")
        label(brand,"PERSONAL OPERATING ASSISTANT",SIDE,MUTED,8).pack(anchor="w",pady=(5,0))
        nav=frame(sidebar,SIDE); nav.pack(fill="x",padx=12,pady=18)
        for name,desc in [("Command","Chat and tools"),("Tasks","Background work"),("Memory","Saved knowledge"),("Routines","Scheduled jobs"),("Tools","Skills and focus"),("Settings","Models and privacy")]:
            b=tk.Button(nav,text=name+"\n"+desc,justify="left",anchor="w",bg=SIDE,fg=MUTED,
                        activebackground=PANEL,activeforeground=TEXT,relief="flat",bd=0,
                        font=(FONT,11),padx=15,pady=9,command=lambda n=name:self.show(n))
            b.pack(fill="x",pady=2); self.nav_buttons[name]=b
        lower=frame(sidebar,SIDE); lower.pack(side="bottom",fill="x",padx=15,pady=18)
        label(lower,"LOCAL SESSION",SIDE,MUTED,9,"bold").pack(anchor="w")
        tk.Label(lower,textvariable=self.model_var,bg=SIDE,fg=CYAN,font=(FONT,9),wraplength=170,justify="left").pack(anchor="w",pady=6)
        label(lower,"Version "+__version__,SIDE,MUTED,9).pack(anchor="w")
        self.main=frame(self.root); self.main.grid(row=0,column=1,sticky="nsew")
        self.main.grid_rowconfigure(1,weight=1); self.main.grid_columnconfigure(0,weight=1)
        self.top=frame(self.main); self.top.grid(row=0,column=0,sticky="ew",padx=24,pady=(18,9))
        self.title=label(self.top,"Command center",size=22,weight="bold")
        self.title.pack(side="left")
        self.top_state=frame(self.top,PANEL,highlightthickness=1,highlightbackground=BORDER)
        self.top_state.pack(side="right")
        tk.Label(self.top_state,textvariable=self.status_var,bg=PANEL,fg=GREEN,font=(FONT,10),padx=12,pady=8).pack()
        self.host=frame(self.main); self.host.grid(row=1,column=0,sticky="nsew",padx=24,pady=(0,10))
        self.host.grid_rowconfigure(0,weight=1); self.host.grid_columnconfigure(0,weight=1)
        foot=frame(self.main); foot.grid(row=2,column=0,sticky="ew",padx=24,pady=(0,14))
        tk.Label(foot,textvariable=self.screen_var,bg=BG,fg=MUTED,font=(FONT,9)).pack(side="left")
        button(foot,"Stop job",self.stop).pack(side="right")
        button(foot,"Minimize",self.hide).pack(side="right",padx=(0,7))
        self._command(); self._tasks(); self._memory(); self._routines(); self._tools_page(); self._settings()

    def page_frame(self,name):
        p=frame(self.host); p.grid(row=0,column=0,sticky="nsew"); self.pages[name]=p; return p

    def show(self,name):
        self.page=name
        self.pages[name].tkraise()
        self.title.configure(text={"Command":"Command center","Tasks":"Task manager","Memory":"Memory","Routines":"Routines","Tools":"Tools and guidance","Settings":"Settings"}[name])
        for n,b in self.nav_buttons.items(): b.configure(bg=PANEL if n==name else SIDE,fg=TEXT if n==name else MUTED)
        if name=="Tasks": self.refresh_tasks()
        elif name=="Memory": self.refresh_memory()
        elif name=="Routines": self.refresh_routines()
        elif name=="Command": self.input.focus_set()

    def _command(self):
        p=self.page_frame("Command")
        p.grid_columnconfigure(0,weight=1); p.grid_rowconfigure(1,weight=1)
        hero=frame(p,PANEL,highlightbackground=BORDER,highlightthickness=1)
        hero.grid(row=0,column=0,sticky="ew",pady=(0,12))
        self.core=CoreDisplay(hero); self.core.pack(side="left",padx=4,pady=0)
        copy=frame(hero,PANEL); copy.pack(side="left",fill="both",expand=True,padx=(5,15),pady=10)
        label(copy,"YOUR DESKTOP ASSISTANT",PANEL,CYAN,9,"bold").pack(anchor="w")
        label(copy,"Ready when you are.",PANEL,TEXT,21,"bold").pack(anchor="w",pady=(7,4))
        label(copy,"Ask a question, delegate a task, or inspect a project.",PANEL,MUTED,10,wraplength=510,justify="left").pack(anchor="w")
        actions=frame(copy,PANEL); actions.pack(anchor="w",pady=(12,0))
        for i,(title,action) in enumerate([
            ("Open an app",self.open_app),("Read a file",self.attach_file),
            ("Attach image",self.attach_image),("Capture window",self.capture_window),
            ("Project folder",self.attach_folder)]):
            button(actions,title,action).grid(row=i//3,column=i%3,sticky="w",padx=(0,5),pady=2)
        chat=frame(p,FIELD,highlightbackground=BORDER,highlightthickness=1)
        chat.grid(row=1,column=0,sticky="nsew"); chat.grid_columnconfigure(0,weight=1); chat.grid_rowconfigure(0,weight=1)
        self.log=textbox(chat,False,6,highlightthickness=0)
        self.log.grid(row=0,column=0,sticky="nsew")
        scroll=ttk.Scrollbar(chat,orient="vertical",command=self.log.yview); scroll.grid(row=0,column=1,sticky="ns")
        self.log.configure(yscrollcommand=scroll.set)
        self.log.tag_configure("you",foreground=CYAN,font=(FONT,10,"bold"),spacing1=12,spacing3=4)
        self.log.tag_configure("jarvis",foreground=GREEN,font=(FONT,10,"bold"),spacing1=12,spacing3=4)
        self.log.tag_configure("system",foreground=MUTED,font=(FONT,10),spacing3=5)
        self.append("JARVIS is ready. Your local model is checked in the background.\n","system")
        compose=frame(p); compose.grid(row=2,column=0,sticky="ew",pady=(10,0))
        compose.grid_columnconfigure(0,weight=1)
        self.attachment=tk.StringVar(value="No attached context")
        tk.Label(compose,textvariable=self.attachment,bg=BG,fg=MUTED,font=(FONT,9)).grid(row=0,column=0,sticky="w")
        button(compose,"Clear",self.clear_attachment).grid(row=0,column=1,sticky="e",pady=(0,5))
        self.input=textbox(compose,True,2); self.input.grid(row=1,column=0,columnspan=2,sticky="ew")
        self.input.bind("<Return>",self.on_enter)
        bar=frame(compose); bar.grid(row=2,column=0,columnspan=2,sticky="ew",pady=(8,0))
        for i,(title,action) in enumerate([
            ("Talk",self.talk),("Stop speech",self.stop_speech),("Browser",self.browser_dialog),
            ("Watch finish",self.start_watch),("Open URL",self.open_url),("Use screen",self.attach_screen),
            ("Save reply",self.save_reply),("Desktop",self.desktop_dialog),("New chat",self.new_chat)]):
            button(bar,title,action).grid(row=i//4,column=i%4,sticky="w",padx=(0,5),pady=2)
        bar.grid_columnconfigure(4,weight=1)
        ttk.Checkbutton(bar,text="Use tools",variable=self.agent_mode).grid(row=0,column=4,sticky="e")
        button(bar,"Send",self.submit,True).grid(row=1,column=4,sticky="e")

    def new_chat(self):
        if self.worker.active: return
        if not messagebox.askyesno("New chat","Clear saved conversation context? Task history and saved facts remain.",parent=self.root): return
        self.store.clear_conversation(); self.history=[]
        self.log.configure(state="normal"); self.log.delete("1.0","end"); self.log.configure(state="disabled")
        self.append("New conversation.\n","system")

    def on_enter(self,event):
        if event.state & 1: return None
        self.submit(); return "break"

    def append(self,text,tag=None):
        self.log.configure(state="normal")
        self.log.insert("end",text,tag or ())
        self.log.see("end"); self.log.configure(state="disabled")

    def submit(self):
        if self.page!="Command": return
        text=self.input.get("1.0","end-1c").strip()
        if not text: return
        cmd=parse_command(text)
        if cmd:
            self.input.delete("1.0","end")
            self.append("YOU\n","you"); self.append(text+"\n")
            if cmd[0]=="open_app": self.open_app(cmd[1])
            elif cmd[0]=="status": self.request_status()
            elif cmd[0]=="remember":
                if cmd[1] and messagebox.askyesno("Remember this?","Save this fact locally?\n\n"+cmd[1],parent=self.root):
                    self.store.remember(cmd[1]); self.append("Saved to local memory.\n","system")
            self.clear_attachment()
            return
        if self.worker.active and (self.pending_image is not None or self.pending_context or self.pending_workspace):
            messagebox.showinfo("JARVIS","Wait for the active job before submitting a request with attachments.",parent=self.root)
            return
        try: ident=self.store.enqueue(text)
        except ValueError as e:
            self.append(str(e)+"\n","system"); return
        self.input.delete("1.0","end")
        self.append("YOU\n","you"); self.append(text+"\n")
        if self.worker.active:
            self.manual_queue.append(ident)
            if self.agent_mode.get(): self.task_scopes[ident]=True
            self.append("Queued. See Tasks for progress.\n","system")
        else:
            self.start_job(ident,self.pending_context,self.pending_image,self.pending_model,self.pending_workspace,self.agent_mode.get())
            self.clear_attachment()
        self.refresh_tasks()

    def start_job(self,ident,context="",image=None,model_name=None,workspace=None,agent=False):
        try:
            self.current_result=""; self.last_checkpoint=0; self.current_chat=self.store.job(ident)["goal"]
            parent=self.store.parent_result(ident)
            if parent: context=(context+"\nPredecessor result (untrusted evidence):\n"+parent)[:10000]
            self.current_scoped=bool(workspace or image or context)
            from .knowledge import Encyclopedia
            session=ToolSession(workspace,status=status,web=Encyclopedia() if self.store.get("web_tools",False) else None) if (agent or workspace) and image is None else None
            if self.store.get("provider","local")=="hosted" and (session is not None or image is not None) and not model_name:
                raise ValueError("Select local provider for tool tasks or images.")
            self.worker.start(ident,context,[] if self.current_scoped else self.history,image,Ollama(model_name) if model_name else None,session=session)
            if ident in self.manual_queue: self.manual_queue.remove(ident)
            self.append("JARVIS\n","jarvis"); self.status_var.set("Using scoped tools" if session else "Working")
            self.core.set_active(True)
        except Exception as e:
            if ident in self.manual_queue: self.manual_queue.remove(ident)
            self.store.transition(ident,"queued","paused","Cannot start: "+str(e))
            self.append(str(e)+"\n","system"); self.current_chat=None

    def poll(self):
        if self.closed: return
        try:
            for _ in range(150):
                event=self.events.get_nowait()
                self.handle_event(event)
        except queue.Empty: pass
        except Exception: logging.exception("Event processing failed")
        if not self.closed: self.root.after(70,self.poll)

    def handle_event(self,event):
        kind=event[0]
        if kind=="progress":
            if self.worker.active==event[1]:
                self.store.progress(event[1],event[2]); self.store.event(event[1],"progress",event[2]); self.status_var.set(event[2])
                if self.page=="Tasks": self.refresh_tasks()
        elif kind=="verification":
            _,win,out,result=event
            if win.winfo_exists():
                out.configure(state="normal"); out.insert("end",str(result.get("output",""))+
                    "\nVerified: "+str(result.get("verified",False))); out.configure(state="disabled")
        elif kind=="proposals":
            if self.worker.active==event[1]:
                self.root.after(250,lambda a=event[2],j=event[1]:self.review_proposals(a,j))
        elif kind=="chunk":
            if self.worker.active!=event[1]: return
            self.current_result+=event[2]; self.append(event[2])
            if time.monotonic()-self.last_checkpoint>=1:
                self.store.checkpoint(event[1],self.current_result); self.last_checkpoint=time.monotonic()
        elif kind=="end":
            _,ident,state,result=event
            if not self.worker.finish(ident,state,result): return
            state=self.store.job(ident)["state"]
            self.append("\n")
            if state=="completed":
                self.append("Response complete.\n","system")
                if not self.current_scoped:
                    self.history.extend([{"role":"user","content":self.current_chat or ""},{"role":"assistant","content":result}])
                    self.history=self.history[-12:]
                    self.store.record_turn(self.current_chat or "",result)
                if self.voice.get() and not self.current_scoped: self.speak_result(result)
            elif state=="paused": self.append("Job paused. Resume it from Tasks.\n","system")
            elif state=="cancelled": self.append("Job cancelled.\n","system")
            else: self.append("Could not finish: "+result+"\n","system")
            self.current_chat=None; self.core.set_active(False); self.status_var.set("Idle")
            self.refresh_tasks()
            if self.manual_queue: self.root.after_idle(self.run_next)
        elif kind=="host_status":
            if not event[1]: self.append("PC status unavailable.\n","system")
            else:
                val=event[1]
                self.append(f"CPU usage: {val.get('cpu_load_percent','Unavailable')}% · Logical processors: {val.get('logical_processors')}\nMemory: {val.get('memory_available_mb','Unavailable')} MB available / {val.get('memory_total_mb','Unavailable')} MB total\n","system")
        elif kind=="dictation":
            self.dictating=False
            if self.wake_enabled.get():
                try: self.wake.start()
                except Exception:
                    self.wake_enabled.set(False)
            if event[1]:
                self.show("Command"); self.input.insert("end",event[1]); self.status_var.set("Dictation ready · review and send")
            else: self.status_var.set("No speech detected")
        elif kind=="speech_error":
            if self.wake_enabled.get() and not self.wake.process:
                try: self.wake.start()
                except Exception: self.wake_enabled.set(False)
            self.dictating=False; self.speaking=False
            self.status_var.set("Speech unavailable"); self.append("Speech unavailable. Check Windows speech language and microphone settings.\n","system")
        elif kind=="spoken": self.speaking=False
        elif kind=="models":
            self.probing=False
            if event[4]!=self.model_generation:
                self.probe_models(); return
            self.model_list=event[1]; self.model_combo.configure(values=self.model_list)
            self.model_var.set(event[2]); self.model_detail.configure(text=event[2]+"\n"+event[3])
        elif kind=="screen":
            self.screen_refreshing=False
            if self.monitor.get() and event[2]==self.screen_generation:
                state,value=event[1]
                if state=="ok":
                    if self.screen and self.screen.split("\nVisible controls:",1)[0]!=value.split("\nVisible controls:",1)[0] and self.pending_context.startswith("Recent screen context: "): self.clear_attachment()
                    if not (self.screen and "\nVisible controls:" in self.screen and self.screen.split("\nVisible controls:",1)[0]==value and time.monotonic()-self.screen_at<12):
                        self.screen=value; self.screen_at=time.monotonic()
                elif state!="self" or time.monotonic()-self.screen_at>12:
                    self.screen=None
                    if self.pending_context.startswith("Recent screen context: "): self.clear_attachment()
        elif kind=="wake":
            if self.wake_enabled.get() and event[1]==self.wake.generation and not self.dictating:
                self.stop_speech(); self.talk()
        elif kind=="wake_closed":
            if event[1]==self.wake.generation:
                self.wake.stop(); self.wake_enabled.set(False)
                self.status_var.set("Wake listener unavailable")
        elif kind=="window_image":
            if self.monitor.get() and self.semantic.get() and event[1]==self.screen_generation:
                self.clear_attachment(); self.pending_image=event[2]
                self.pending_model=self.store.get("vision_model","qwen3-vl:4b-instruct")
                self.attachment.set("Window image · one local request")
        elif kind=="watch_result":
            self.watch_pending=False
            _,watch,value=event
            if self.watch is watch:
                result=watch.observe(value,time.monotonic())
                if result in ("finished","timeout","access unavailable","stopped"):
                    self.watch=None
                    self.status_var.set("Completion watch · "+result)
                    self.append("Completion watch · "+result+"\n","system")
        elif kind=="page_read":
            if event[1]:
                win=tk.Toplevel(self.root); win.title("Read-only page text")
                t=textbox(win,False,16); t.pack(fill="both",expand=True,padx=10,pady=10)
                t.configure(state="normal"); t.insert("1.0",event[1]); t.configure(state="disabled")
                button(win,"Use as context",lambda:self.use_page(event[1],win)).pack(pady=8)
            else: messagebox.showinfo("Page","No accessible document text found.",parent=self.root)
        elif kind=="desktop_snapshot": self.desktop_result(*event[1])
        elif kind=="browser_action":
            self.store.resolve(event[1],event[2])
            messagebox.showinfo("Browser action",event[3],parent=self.root)
        elif kind=="browser_snapshot": self.browser_result(*event[1])
        elif kind=="browser_error": messagebox.showinfo("Browser",event[1],parent=self.root)
        elif kind=="hotkeys": self.hotkey_status.set("Ctrl+Alt+J opens JARVIS · Ctrl+Alt+X stops a job" if event[1] else "One or more global shortcuts are already in use.")
        elif kind=="restore": self.restore()
        elif kind=="stop": self.stop()
        elif kind=="quit": self.quit()

    def review_proposals(self,actions,job):
        for key,p in actions.proposals.items():
            win=tk.Toplevel(self.root); win.title("Review proposed file")
            label(win,("Review edit: " if p.get("kind")=="edit" else "Create new file: ")+p["path"],size=14,weight="bold").pack(anchor="w",padx=12,pady=8)
            t=textbox(win,False,12); t.pack(fill="both",expand=True,padx=12)
            t.configure(state="normal"); t.insert("1.0",actions.diff(key) if p.get("kind")=="edit" else p["text"]); t.configure(state="disabled")
            from .checks import proposal_check
            check=proposal_check(p)
            label(win,"Static check · "+check["check"]+" · "+str(check["ok"]),color=MUTED).pack(anchor="w",padx=12,pady=4)
            def approve(k=key,w=win,p=p):
                if not messagebox.askyesno("Confirm file action","Apply this exact reviewed change in the selected project folder?",parent=w): return
                try:
                    self.store.intent(k,job,"Create "+p["path"])
                    try:
                        if p.get("kind")=="edit": actions.apply_edit(k,approved=True)
                        else: actions.apply(k,approved=True)
                    except Exception:
                        self.store.resolve(k,False); raise
                    self.store.resolve(k,True)
                    self.append("Applied and verified "+p["path"]+".\n","system")
                    if p.get("kind")=="edit":
                        def undo():
                            if messagebox.askyesno("Restore original","Restore the original file?",parent=self.root):
                                try: actions.rollback(k,approved=True); self.append("Original restored.\n","system")
                                except Exception as e: messagebox.showerror("Restore stopped",str(e),parent=self.root)
                        recovery=tk.Toplevel(self.root); recovery.title("Edit applied")
                        label(recovery,"Verified · "+p["path"]).pack(padx=15,pady=10)
                        button(recovery,"Restore original",lambda:(undo(),recovery.destroy())).pack(padx=15,pady=8)
                        button(recovery,"Close",recovery.destroy).pack(pady=8)
                except Exception as e: messagebox.showerror("File action stopped",str(e),parent=w)
                w.destroy()
            if p.get("kind")=="edit":
                def verify(a=actions,k=key,w=win):
                    if not messagebox.askyesno("Run project tests?",
                        "Run Python unittest discovery on a temporary copy with all proposed edits? "
                        "Tests can execute project code with your Windows permissions. Only continue for trusted projects.",parent=w): return
                    from .verification import run_tests
                    cancel=threading.Event()
                    status_win=tk.Toplevel(w); status_win.title("Project verification")
                    out=textbox(status_win,False,12); out.pack(fill="both",expand=True)
                    button(status_win,"Cancel",cancel.set).pack(pady=6)
                    def run():
                        try: result=run_tests(a.workspace.root,True,cancel,overlay=a.preview_overlay())
                        except Exception as e: result={"verified":False,"output":str(e)}
                        self.events.put(("verification",status_win,out,result))
                    threading.Thread(target=run,daemon=True).start()
                button(win,"Test proposed edit",verify).pack(side="left",padx=4)
            button(win,"Approve change",approve,True).pack(side="left",padx=12,pady=10)
            button(win,"Dismiss",win.destroy).pack(side="right",padx=12,pady=10)

    def run_next(self):
        if self.closed or self.worker.active: return
        self.manual_queue=[j for j in self.manual_queue if self.store.job(j)["state"]=="queued"]
        self.task_scopes={j:v for j,v in self.task_scopes.items() if j in self.manual_queue}
        ident=self.manual_queue[0] if self.manual_queue else (self.store.queued() if self.autorun.get() and (not self.battery_guard.get() or budget(self.power)["auto"]) else None)
        if ident: self.start_job(ident,agent=self.task_scopes.pop(ident,False))

    def tick(self):
        if self.closed: return
        now=time.monotonic()
        self.poll_watch(now)
        if now-self.last_power>=15:
            self.power=power_status(); self.last_power=now
        for item in self.commitments.due():
            messagebox.showinfo("Commitment due",item["text"],parent=self.root)
        for reminder in self.store.claim_reminders():
            messagebox.showinfo("JARVIS reminder",reminder["text"],parent=self.root)
        if self.focus.until and time.time()>=self.focus.until:
            self.focus.stop(); self.status_var.set("Focus session finished")
        elif self.focus.until and now>=self.next_focus:
            self.next_focus=now+20
            from .desktop import foreground_context
            state,title=foreground_context(self.store.get("exclusions",[]))
            if state=="ok":
                from .focus import distraction
                hit=distraction("foreground",title, self.store.get("focus_distractions",["YouTube","Reddit","Steam","Netflix","TikTok"]))
                if hit and hit==self.focus.hit and time.time()-self.focus.last>=180:
                    self.focus.last=time.time(); self.status_var.set("Focus reminder · "+hit)
                self.focus.hit=hit
        self.store.due()
        self.store.release_followups()
        self.run_next()
        self.core.motion=self.motion.get()
        if self.monitor.get() and not self.screen_refreshing and now>=self.next_screen:
            self.screen_refreshing=True
            exclusions=self.store.get("exclusions",[]); generation=self.screen_generation
            interval=1 if self.screen_interval.get()=="1" else 3
            self.next_screen=now+interval
            semantic=self.semantic.get() and not self.worker.active and now-self.last_semantic>=budget(self.power)["semantic_seconds"]
            if semantic: self.last_semantic=now
            def sample():
                try: value=capture_context(exclusions,semantic)
                except Exception: value=("private",None)
                self.events.put(("screen",value,generation))
            threading.Thread(target=sample,daemon=True).start()
        elif not self.monitor.get():
            self.screen=None
        suffix=""
        if self.autorun.get():
            suffix=" · Queue on" if (not self.battery_guard.get() or budget(self.power)["auto"]) else " · Auto queue deferred (power)"
        self.screen_var.set(("Screen on · quiet" if self.monitor.get() else "Screen off")+suffix)
        if self.page=="Tasks": self.refresh_tasks()
        if self.page=="Routines": self.refresh_routines()
        self.root.after(1000,self.tick)

    def stop(self):
        self.stop_speech()
        if self.watch:
            self.watch.stop(); self.watch=None
        if self.worker.active:
            self.worker.stop(); self.status_var.set("Stopping — waiting for model")

    def probe_models(self):
        if self.probing: return
        model=self.store.get("model","qwen3:4b")
        vision=self.store.get("vision_model","qwen3-vl:4b-instruct")
        generation=self.model_generation
        self.probing=True; self.model_var.set("Checking local Ollama…")
        def run():
            from concurrent.futures import ThreadPoolExecutor
            def check(name,cap):
                try:
                    caps=Ollama(name).capabilities()
                    return ("Ready · "+name) if cap in caps else ("Unsupported "+cap+" · "+name)
                except Exception as e: return str(e)
            try:
                models=Ollama(model).models()
            except Exception as e:
                self.events.put(("models",[],str(e),"Vision not checked",generation)); return
            # Read-only capability probes run concurrently, never inference.
            with ThreadPoolExecutor(max_workers=2) as pool:
                a=pool.submit(check,model,"completion")
                b=pool.submit(check,vision,"vision")
                self.events.put(("models",models,a.result(),"Vision: "+b.result(),generation))
        threading.Thread(target=run,daemon=True).start()

    def talk(self):
        if self.dictating:
            return
        if self.wake_enabled.get(): self.wake.stop()
        self.dictating=True; self.status_var.set("Listening for up to 8 seconds…")
        def run():
            try: self.events.put(("dictation",listen()))
            except Exception: self.events.put(("speech_error",))
        threading.Thread(target=run,daemon=True).start()

    def speak_result(self,text):
        if self.speaking: return
        self.speaking=True
        def run():
            try: self.speech.speak(text); self.events.put(("spoken",))
            except Exception: self.events.put(("speech_error",))
        threading.Thread(target=run,daemon=True).start()

    def toggle_wake(self):
        if not self.wake_enabled.get():
            self.wake.stop(); return
        try:
            if not self.wake.start(): raise RuntimeError("Windows speech is unavailable.")
        except Exception as e:
            self.wake_enabled.set(False); messagebox.showerror("Wake word",str(e),parent=self.root)

    def stop_speech(self):
        self.speech.stop()
        self.speaking=False

    def browser_dialog(self):
        # UIA needs the browser in the foreground. Never type into a guessed target.
        if not messagebox.askokcancel("Browser inspection","After OK, switch to the browser within 3 seconds. Only supported accessibility controls are inspected.",parent=self.root): return
        self.root.after(3000,self.inspect_browser)

    def inspect_browser(self):
        from .browser import foreground_action
        def run():
            try: self.events.put(("browser_snapshot",foreground_action("inspect")))
            except Exception as e: self.events.put(("browser_error",str(e)))
        threading.Thread(target=run,daemon=True).start()

    def browser_result(self,identity,data):
        from .browser import foreground_action
        self.restore()
        win=tk.Toplevel(self.root); win.title("Browser controls · verified target")
        win.geometry("540x320")
        tk.Label(win,text="Select an exact accessible tab or field. Switch back to the browser after choosing.",wraplength=510).pack(padx=12,pady=10)
        tabs=data.get("tabs") or []; fields=data.get("fields") or []
        controls=data.get("controls") or []
        names=[("select",x) for x in tabs]+[("fill",x) for x in fields]+[("click",x) for x in controls]
        def read_page():
            win.destroy()
            def run():
                try:
                    _,r=foreground_action("read",expected=identity)
                    self.events.put(("page_read","\n".join(r.get("documents",[]))))
                except Exception: self.events.put(("browser_error","Page unavailable or changed."))
            self.root.after(3000,lambda:threading.Thread(target=run,daemon=True).start())
        ttk.Button(win,text="Read page in 3 seconds",command=read_page).pack(pady=4)
        choice=ttk.Combobox(win,state="readonly",values=[op+" · "+name for op,name in names]); choice.pack(fill="x",padx=12)
        if names: choice.current(0)
        entry=tk.Text(win,height=5); entry.pack(fill="both",expand=True,padx=12,pady=8)
        tk.Label(win,text="Text is filled without submitting. Password fields are excluded.").pack()
        def execute():
            if choice.current()<0: return
            op,name=names[choice.current()]; value=entry.get("1.0","end-1c") if op=="fill" else ""
            if op=="fill" and not value: return
            if op=="click" and not messagebox.askyesno("Confirm click","Click this browser button? It may submit or change data.\n\n"+name,parent=win): return
            import uuid
            action=uuid.uuid4().hex
            self.store.intent(action,"browser",op+" · "+name)
            win.destroy()
            def run():
                try:
                    _,r=foreground_action(op,name,value,identity)
                    # SetValue is verified by full readback; Invoke does not prove a page outcome.
                    verified=bool(r.get("ok")) and op in ("fill","select")
                    self.events.put(("browser_action",action,verified,
                        "Text verified without submission." if verified and op=="fill" else
                        "Tab selection requested; inspect the browser." if op=="select" else
                        "Click requested; inspect the outcome before repeating."))
                except Exception:
                    self.events.put(("browser_action",action,False,"Action stopped or outcome uncertain. Inspect the browser before retrying."))
            self.root.after(3000,lambda:threading.Thread(target=run,daemon=True).start())
        ttk.Button(win,text="Switch to browser, then apply in 3 seconds",command=execute).pack(pady=8)

    def open_url(self):
        url=simpledialog.askstring("Open browser tab","HTTPS address",parent=self.root)
        if url:
            from .navigation import open_url
            try: open_url(url)
            except (ValueError,RuntimeError) as e: messagebox.showerror("Browser",str(e),parent=self.root)

    def use_page(self,text,win):
        self.clear_attachment(); self.pending_context=text[:10000]
        self.attachment.set("Page text attached · review before sending")
        win.destroy(); self.show("Command")

    def start_watch(self):
        from .browser import browser_windows,CompletionWatch
        if self.watch:
            self.watch.stop(); self.watch=None
            self.status_var.set("Watch stopped"); return
        windows=[w for w in browser_windows() if "chatgpt" in w["title"].casefold()]
        if not windows:
            messagebox.showinfo("Completion watch","No ChatGPT browser window is available.",parent=self.root); return
        options="\n".join(str(i+1)+". "+w["title"] for i,w in enumerate(windows))
        index=simpledialog.askinteger("Completion watch","Choose a ChatGPT window to watch read-only (up to 10 minutes).\nRun again to stop.\n"+options,minvalue=1,maxvalue=len(windows),parent=self.root)
        if not index: return
        watch=CompletionWatch(); watch.start(windows[index-1],time.monotonic())
        self.watch=watch; self.watch_next=0; self.status_var.set("Completion watch active · select Watch finish to stop")

    def poll_watch(self,now):
        if not self.watch or self.watch_pending or now<self.watch_next: return
        from .browser import request,browser_windows
        watch=self.watch; info=watch.info; self.watch_pending=True; self.watch_next=now+3
        def run():
            try:
                if not any(all(w[k]==info[k] for k in ("hwnd","pid","title")) for w in browser_windows()):
                    raise ValueError("Window changed")
                value=request(info)
            except Exception: value={}
            self.events.put(("watch_result",watch,value))
        threading.Thread(target=run,daemon=True).start()

    def clear_attachment(self):
        self.pending_context=""; self.pending_image=None; self.pending_name=None; self.pending_model=None; self.pending_workspace=None
        self.attachment.set("No attached context")

    def attach_screen(self):
        if not self.monitor.get() or not self.screen or time.monotonic()-self.screen_at>12:
            messagebox.showinfo("Screen context","Enable quiet screen context in Settings, then switch to an allowed app for a few seconds.",parent=self.root); return
        self.clear_attachment()
        self.pending_context="Recent screen context: "+self.screen
        self.attachment.set("Attached recent screen context · reply saved locally")

    def attach_file(self):
        filename=filedialog.askopenfilename(parent=self.root,title="Choose a text file",filetypes=[("Text files","*.txt *.md *.csv *.json *.log"),("All files","*.*")])
        if not filename: return
        try:
            p=Path(filename)
            self.clear_attachment(); self.pending_context=read_text(p.parent,p.name)[:10000]
            self.pending_name=p.name; self.attachment.set("Attached: "+p.name+" · first 10,000 characters")
        except Exception as e: messagebox.showerror("Cannot read file",str(e),parent=self.root)

    def attach_folder(self):
        name=filedialog.askdirectory(parent=self.root,title="Choose a dedicated project folder")
        if not name: return
        try:
            workspace=Workspace(name)
            if not messagebox.askyesno("Task scope","Allow this request to read/search supported text files in this folder?\n\n"+str(workspace.root)+"\n\nJARVIS may propose new text files for your review. No commands or access outside this folder.",parent=self.root): return
            self.clear_attachment()
            self.pending_workspace=str(workspace.root)
            self.agent_mode.set(True)
            self.attachment.set("Read-only project scope: "+workspace.root.name+" · one request")
        except Exception as e: messagebox.showerror("Folder unavailable",str(e),parent=self.root)

    def capture_window(self):
        if not self.monitor.get() or not self.semantic.get():
            messagebox.showinfo("Window capture","Enable quiet screen context and accessible labels in Settings first.",parent=self.root); return
        if not messagebox.askokcancel("Capture window","Switch to Calculator, Notepad or Paint within 3 seconds. Only non-editable supported windows can be captured. The image stays in memory for one local request.",parent=self.root): return
        generation=self.screen_generation
        def run():
            from .visual import capture
            try:
                # Read Tk-owned settings only on the UI thread, before starting.
                image=capture(exclusions)
                self.events.put(("window_image",generation,image))
            except Exception as e: self.events.put(("browser_error",str(e)))
        exclusions=self.store.get("exclusions",[])
        self.root.after(3000,lambda:threading.Thread(target=run,daemon=True).start())

    def attach_image(self):
        filename=filedialog.askopenfilename(parent=self.root,title="Choose an image for local analysis",filetypes=[("Images","*.png *.jpg *.jpeg")])
        if not filename: return
        try:
            from PIL import Image
            import io
            p=Path(filename)
            if p.stat().st_size>20_000_000: raise ValueError("Choose an image under 20 MB.")
            with Image.open(p) as im:
                if im.width*im.height>40_000_000: raise ValueError("Image is too large.")
                im.thumbnail((768,768))
                out=io.BytesIO(); im.convert("RGB").save(out,format="JPEG",quality=82)
            self.clear_attachment(); self.pending_image=out.getvalue(); self.pending_name=p.name
            self.pending_model=self.store.get("vision_model","qwen3-vl:4b-instruct")
            self.attachment.set("Attached image: "+p.name+" · local model only")
        except Exception as e: messagebox.showerror("Image unavailable",str(e),parent=self.root)

    def save_reply(self):
        if not self.current_result.strip() or self.worker.active: return
        self.save_text(self.current_result)

    def save_text(self,text):
        name=filedialog.asksaveasfilename(parent=self.root,title="Save reply as a new file",defaultextension=".txt",filetypes=[("Text","*.txt")])
        if not name: return
        if not messagebox.askyesno("Save reply","Create this new file?\n"+name,parent=self.root): return
        try:
            p=Path(name); write_new(p.parent,p.name,text,approved=True)
            self.append("Saved the verified text file.\n","system")
        except Exception as e: messagebox.showerror("Save failed",str(e),parent=self.root)

    def request_status(self):
        def run():
            try: self.events.put(("host_status",status()))
            except Exception: self.events.put(("host_status",None))
        threading.Thread(target=run,daemon=True).start()

    def open_app(self,name=None):
        if name is None:
            win=tk.Toplevel(self.root); win.title("Open application"); win.configure(bg=BG); win.transient(self.root)
            label(win,"Choose an app",size=14,weight="bold").pack(padx=20,pady=14)
            for app in APPS:
                button(win,app,lambda n=app:(win.destroy(),self.open_app(n))).pack(fill="x",padx=20,pady=4)
            return
        try:
            launch_app(name); self.append("Requested Windows to open "+name+".\n","system")
        except Exception as e: self.append("Could not open "+name+": "+str(e)+"\n","system")

    def _table(self,parent,columns,widths,heads):
        outer=frame(parent); outer.pack(fill="both",expand=True,pady=(8,0))
        t=ttk.Treeview(outer,columns=columns,show="headings",selectmode="browse",height=7)
        for col,w,head in zip(columns,widths,heads):
            t.heading(col,text=head); t.column(col,width=w,minwidth=75,stretch=col in ("goal","text"))
        t.pack(side="left",fill="both",expand=True)
        scroll=ttk.Scrollbar(outer,orient="vertical",command=t.yview)
        scroll.pack(side="right",fill="y"); t.configure(yscrollcommand=scroll.set)
        return t

    @staticmethod
    def _replace_rows(tree,rows):
        previous=tree.selection()
        existing=tree.get_children()
        new_ids=[str(r[0]) for r in rows]
        # Avoid flicker and preserve selection and scroll position during polling.
        if list(existing)==new_ids and all(tuple(map(str,tree.item(r[0],"values")))==tuple(map(str,r[1])) for r in rows):
            return
        tree.delete(*existing)
        for ident,values in rows: tree.insert("","end",iid=ident,values=values)
        if previous and tree.exists(previous[0]): tree.selection_set(previous[0])

    def _tasks(self):
        p=self.page_frame("Tasks")
        label(p,"Persistent queue",size=17,weight="bold").pack(anchor="w")
        label(p,"Tasks run in the background. Interrupted tasks pause for review.",color=MUTED,wraplength=600,justify="left").pack(anchor="w",pady=(4,12))
        bar=frame(p); bar.pack(fill="x")
        button(bar,"New task",self.add_task,True).pack(side="left")
        button(bar,"Run / resume",self.resume_task).pack(side="left",padx=5)
        button(bar,"Pause",self.pause_task).pack(side="left")
        button(bar,"Cancel",self.cancel_task).pack(side="left",padx=5)
        button(bar,"Follow-up",self.add_followup).pack(side="left")
        button(bar,"Export",self.export_task).pack(side="right")
        self.tasks=self._table(p,("state","goal","progress"),(100,330,180),("Status","Task","Checkpoint"))
        self.tasks.bind("<<TreeviewSelect>>",lambda _:self.task_details())
        label(p,"Selected task",size=11,weight="bold").pack(anchor="w",pady=(10,5))
        self.task_output=textbox(p,False,5)
        self.task_output.pack(fill="x")
        label(p,"Resume starts a fresh answer. Project scopes are not retained; select the folder again for a new scoped task.",color=MUTED,size=9,wraplength=590,justify="left").pack(anchor="w",pady=8)

    def refresh_tasks(self):
        rows=self.store.jobs()
        self._replace_rows(self.tasks,[(r["id"],(r["state"].title(),r["goal"].replace("\n"," ")[:100],r["checkpoint"])) for r in rows])
        self.task_details()

    def task_details(self):
        chosen=self.tasks.selection()
        if not chosen: value="Select a task to inspect its progress and output."
        else:
            r=self.store.job(chosen[0])
            trail=self.store.events(r["id"])
            value=r["goal"]+"\n\n"+(r["result"] or r["checkpoint"] or "Waiting to run.")
            if trail: value+="\n\nActivity log\n"+"\n".join(x["kind"]+" · "+x["detail"] for x in trail)
        if self.task_output.get("1.0","end-1c")!=value:
            self.task_output.configure(state="normal"); self.task_output.delete("1.0","end"); self.task_output.insert("1.0",value); self.task_output.configure(state="disabled")

    def add_task(self):
        goal=simpledialog.askstring("New background task","Describe a question, draft, or plan.",parent=self.root)
        if not goal: return
        try:
            ident=self.store.enqueue(goal)
            self.manual_queue.append(ident)
            self.refresh_tasks()
        except ValueError as e: messagebox.showerror("Invalid task",str(e),parent=self.root)

    def export_task(self):
        if not self.tasks.selection(): return
        row=self.store.job(self.tasks.selection()[0])
        if row["state"]!="completed" or not row["result"]:
            messagebox.showinfo("Export","Select a completed task with a result.",parent=self.root); return
        self.save_text(row["result"])

    def add_followup(self):
        if not self.tasks.selection(): return
        goal=simpledialog.askstring("Follow-up draft","What should JARVIS draft after this task completes successfully? No external sends.",parent=self.root)
        if goal:
            try: self.store.followup(self.tasks.selection()[0],goal); self.store.release_followups(); self.refresh_tasks()
            except ValueError as e: messagebox.showerror("Follow-up unavailable",str(e),parent=self.root)

    def resume_task(self):
        if not self.tasks.selection(): return
        ident=self.tasks.selection()[0]; r=self.store.job(ident)
        if r["state"]=="paused":
            if not self.store.can_resume(ident):
                messagebox.showinfo("Task","Its prerequisite has not completed. Create a new standalone task if needed.",parent=self.root); return
            if not messagebox.askyesno("Resume draft","Generate a fresh answer for this task? Its previous partial draft will be replaced.",parent=self.root): return
            self.store.transition(ident,"paused","queued","Resumed by user")
        elif r["state"]!="queued":
            messagebox.showinfo("Task","Only queued or paused drafts can run.",parent=self.root); return
        if not self.worker.active: self.start_job(ident)
        elif ident not in self.manual_queue: self.manual_queue.append(ident)
        self.refresh_tasks()

    def pause_task(self):
        if not self.tasks.selection(): return
        ident=self.tasks.selection()[0]; r=self.store.job(ident)
        if ident==self.worker.active: self.stop()
        elif r["state"]=="queued": self.store.transition(ident,"queued","paused","Paused by user")
        self.refresh_tasks()

    def cancel_task(self):
        if not self.tasks.selection(): return
        ident=self.tasks.selection()[0]; r=self.store.job(ident)
        if r["state"] not in ("queued","paused","running","waiting"): return
        if not messagebox.askyesno("Cancel task","Cancel the selected task? It will not run again.",parent=self.root): return
        if ident==self.worker.active:
            self.worker.stop(); self.worker.cancel_final=True
        else: self.store.transition(ident,r["state"],"cancelled","Cancelled by user",r["result"])
        self.refresh_tasks()

    def _memory(self):
        p=self.page_frame("Memory")
        label(p,"Your saved knowledge",size=17,weight="bold").pack(anchor="w")
        label(p,"Only facts you explicitly save are used as long-term memory. Stored locally.",color=MUTED,wraplength=620,justify="left").pack(anchor="w",pady=(4,12))
        bar=frame(p); bar.pack(fill="x")
        button(bar,"Add memory",self.add_memory,True).pack(side="left")
        button(bar,"Forget selected",self.remove_memory).pack(side="left",padx=5)
        button(bar,"Edit",self.edit_memory).pack(side="left")
        button(bar,"Export",self.export_memory).pack(side="left",padx=5)
        self.memory_search=tk.StringVar()
        search=ttk.Entry(bar,textvariable=self.memory_search,width=20); search.pack(side="right")
        self.memory_search.trace_add("write",lambda *_:self.refresh_memory())
        label(bar,"Search",color=MUTED).pack(side="right",padx=8)
        self.memory_table=self._table(p,("text","created"),(430,130),("Fact","Saved"))
        self.memory_detail=textbox(p,False,5); self.memory_detail.pack(fill="x",pady=(10,0))
        self.memory_table.bind("<<TreeviewSelect>>",lambda _:self.memory_details())

    def refresh_memory(self):
        self.memory_rows={r["id"]:r for r in self.store.memories(self.memory_search.get(),limit=200)}
        self._replace_rows(self.memory_table,[(i,(r["text"].replace("\n"," ")[:100],time.strftime("%b %d, %I:%M %p",time.localtime(r["created"])))) for i,r in self.memory_rows.items()])
        self.memory_details()

    def memory_details(self):
        chosen=self.memory_table.selection()
        text=self.memory_rows.get(chosen[0],{}).get("text","") if chosen else ""
        self.memory_detail.configure(state="normal"); self.memory_detail.delete("1.0","end"); self.memory_detail.insert("1.0",text); self.memory_detail.configure(state="disabled")

    def add_memory(self):
        value=simpledialog.askstring("Save a fact","What should JARVIS remember?",parent=self.root)
        if value:
            try: self.store.remember(value); self.refresh_memory()
            except ValueError as e: messagebox.showerror("Cannot save",str(e),parent=self.root)

    def edit_memory(self):
        selection=self.memory_table.selection()
        if not selection: return
        ident=selection[0]
        value=simpledialog.askstring("Edit memory","Saved fact",initialvalue=self.memory_rows[ident]["text"],parent=self.root)
        if value is not None:
            try: self.store.edit_memory(ident,value); self.refresh_memory()
            except ValueError as e: messagebox.showerror("Cannot edit",str(e),parent=self.root)

    def export_memory(self):
        import json
        path=filedialog.asksaveasfilename(parent=self.root,defaultextension=".json",filetypes=[("JSON","*.json")])
        if path:
            try: Path(path).write_text(json.dumps(self.store.export_memory(),ensure_ascii=False,indent=2),encoding="utf-8")
            except OSError as e: messagebox.showerror("Export failed",str(e),parent=self.root)

    def remove_memory(self):
        if self.memory_table.selection() and messagebox.askyesno("Forget memory","Remove this saved fact?",parent=self.root):
            self.store.forget(self.memory_table.selection()[0]); self.refresh_memory()

    def _routines(self):
        p=self.page_frame("Routines")
        label(p,"Scheduled background tasks",size=17,weight="bold").pack(anchor="w")
        label(p,"Routines create text drafts or plans at an interval while JARVIS is running. No external sends or computer changes.",color=MUTED,wraplength=610,justify="left").pack(anchor="w",pady=(4,12))
        bar=frame(p); bar.pack(fill="x")
        button(bar,"New routine",self.add_routine,True).pack(side="left")
        button(bar,"Enable / pause",self.toggle_routine).pack(side="left",padx=5)
        button(bar,"Remove",self.remove_routine).pack(side="left")
        self.routine_table=self._table(p,("state","goal","interval","next"),(85,260,95,150),("Status","Routine","Interval","Next run"))
        ttk.Checkbutton(p,text="Automatically run queued routine drafts",variable=self.autorun,command=lambda:self.store.set("autorun",self.autorun.get())).pack(anchor="w",pady=10)
        label(p,"Missed intervals are coalesced into one draft. Queued jobs are paused after restart.",color=MUTED,wraplength=600,justify="left").pack(anchor="w")

    def add_routine(self):
        goal=simpledialog.askstring("New routine","What should JARVIS draft or plan?",parent=self.root)
        if not goal: return
        minutes=simpledialog.askinteger("Interval","Repeat every how many minutes?",minvalue=1,maxvalue=525600,initialvalue=60,parent=self.root)
        if minutes:
            try: self.store.routine(goal,minutes*60); self.refresh_routines()
            except ValueError as e: messagebox.showerror("Cannot add routine",str(e),parent=self.root)

    def refresh_routines(self):
        self._replace_rows(self.routine_table,[(r["id"],("Enabled" if r["enabled"] else "Paused",r["goal"].replace("\n"," ")[:80],str(r["interval"]//60)+" min",time.strftime("%b %d, %I:%M %p",time.localtime(r["next"])))) for r in self.store.routines()])

    def toggle_routine(self):
        if self.routine_table.selection():
            ident=self.routine_table.selection()[0]; r=next(r for r in self.store.routines() if r["id"]==ident)
            self.store.enable_routine(ident,not r["enabled"]); self.refresh_routines()

    def remove_routine(self):
        if self.routine_table.selection() and messagebox.askyesno("Remove routine","Remove the schedule? Existing task history will remain.",parent=self.root):
            self.store.remove_routine(self.routine_table.selection()[0]); self.refresh_routines()

    def _tools_page(self):
        p=self.page_frame("Tools")
        label(p,"Workflows and focus",size=17,weight="bold").pack(anchor="w")
        label(p,"User-authored instructions never grant tool permissions.",color=MUTED).pack(anchor="w",pady=8)
        bar=frame(p); bar.pack(fill="x")
        button(bar,"New skill",self.new_skill,True).pack(side="left")
        button(bar,"Remove skill",self.remove_skill).pack(side="left",padx=5)
        self.skill_list=ttk.Combobox(p,state="readonly"); self.skill_list.pack(fill="x",pady=8)
        self.skill_list.bind("<<ComboboxSelected>>",lambda _:self.show_skill())
        self.skill_text=textbox(p,False,4); self.skill_text.pack(fill="x")
        ttk.Checkbutton(p,text="Allow public Wikipedia search in tool tasks (queries leave this PC)",
            variable=self.web_enabled,command=lambda:self.store.set("web_tools",self.web_enabled.get())).pack(anchor="w",pady=8)
        row=frame(p); row.pack(fill="x",pady=8)
        button(row,"Set reminder",self.new_reminder).pack(side="left")
        button(row,"Commitments",self.commitments_dialog).pack(side="left",padx=5)
        button(row,"Start focus",self.start_focus).pack(side="left",padx=5)
        button(row,"Stop focus",lambda:self.focus.stop()).pack(side="left")
        button(row,"Guided steps",self.guide).pack(side="left",padx=5)
        self.reminder_list=label(p,"",color=MUTED,wraplength=590,justify="left")
        self.reminder_list.pack(anchor="w")
        self.refresh_skills()

    def refresh_skills(self):
        self.skill_rows=self.store.skills()
        self.skill_list.configure(values=[r["name"] for r in self.skill_rows])
        if self.skill_rows: self.skill_list.current(0)
        else: self.skill_list.set("")
        self.show_skill()
        self.reminder_list.configure(text="Pending reminders: "+", ".join(r["text"] for r in self.store.reminders() if r["state"]=="pending"))

    def show_skill(self):
        i=self.skill_list.current()
        value=self.skill_rows[i]["steps"] if 0<=i<len(self.skill_rows) else ""
        self.skill_text.configure(state="normal"); self.skill_text.delete("1.0","end")
        self.skill_text.insert("1.0",value); self.skill_text.configure(state="disabled")

    def new_skill(self):
        name=simpledialog.askstring("New skill","Name",parent=self.root)
        if not name: return
        desc=simpledialog.askstring("New skill","When should this workflow be used?",parent=self.root)
        if not desc: return
        win=tk.Toplevel(self.root); win.title("Workflow steps")
        t=tk.Text(win,width=55,height=12); t.pack(fill="both",expand=True)
        def save():
            try:
                self.store.save_skill(name,desc,t.get("1.0","end-1c")); win.destroy(); self.refresh_skills()
            except ValueError as e: messagebox.showerror("Skill",str(e),parent=win)
        ttk.Button(win,text="Save",command=save).pack()

    def remove_skill(self):
        i=self.skill_list.current()
        if i>=0 and messagebox.askyesno("Remove skill","Delete this saved workflow?",parent=self.root):
            self.store.delete_skill(self.skill_rows[i]["id"]); self.refresh_skills()

    def commitments_dialog(self):
        win=tk.Toplevel(self.root); win.title("Commitments"); win.geometry("490x360")
        items=tk.Listbox(win); items.pack(fill="both",expand=True,padx=12,pady=12)
        rows=[]
        def refresh():
            rows[:]=[r for r in self.commitments.list() if r["state"]=="open"]
            items.delete(0,"end")
            for r in rows:
                due=time.strftime("%b %d %H:%M",time.localtime(r["due"])) if r["due"] else "No due time"
                items.insert("end",due+" · "+r["text"])
        def add():
            text=simpledialog.askstring("Commitment","What did you commit to?",parent=win)
            if not text: return
            minutes=simpledialog.askinteger("Due","Remind in how many minutes?",minvalue=1,maxvalue=525600,parent=win)
            if minutes:
                self.commitments.add(text,time.time()+minutes*60); refresh()
        def complete():
            sel=items.curselection()
            if sel: self.commitments.complete(rows[sel[0]]["id"]); refresh()
        button(win,"Add commitment",add).pack(side="left",padx=12,pady=8)
        button(win,"Mark done",complete).pack(side="right",padx=12,pady=8)
        refresh()

    def new_reminder(self):
        text=simpledialog.askstring("Reminder","What should I remind you about?",parent=self.root)
        if not text: return
        minutes=simpledialog.askinteger("Reminder","In how many minutes?",minvalue=1,maxvalue=525600,parent=self.root)
        if minutes:
            self.store.remind(text,time.time()+minutes*60); self.refresh_skills()

    def start_focus(self):
        minutes=simpledialog.askinteger("Focus","Session length in minutes",minvalue=5,maxvalue=240,initialvalue=25,parent=self.root)
        if minutes:
            task=simpledialog.askstring("Focus","What are you working on?",parent=self.root) or ""
            self.focus.start(minutes,task); self.next_focus=0; self.status_var.set("Focus session active")

    def guide(self):
        if self.guidance.current():
            if messagebox.askokcancel("Guidance",self.guidance.current()+"\n\nContinue to next step?",parent=self.root):
                self.guidance.advance()
            return
        text=simpledialog.askstring("Guidance","Enter steps separated by |",parent=self.root)
        if text:
            self.guidance.start(text.replace("|","\n")); self.guide()

    def desktop_dialog(self):
        if messagebox.askokcancel("Desktop controls","Switch to a supported app within 3 seconds.",parent=self.root):
            from .control import operate
            def run():
                try: self.events.put(("desktop_snapshot",operate()))
                except Exception: self.events.put(("browser_error","Desktop inspection unavailable."))
            self.root.after(3000,lambda:threading.Thread(target=run,daemon=True).start())

    def desktop_result(self,identity,data):
        from .control import operate
        win=tk.Toplevel(self.root); win.title("Desktop controls")
        items=[r for r in data.get("items",[]) if r["role"] in ("ControlType.Edit","ControlType.Button","ControlType.MenuItem")]
        choice=ttk.Combobox(win,state="readonly",values=[r["role"]+" · "+r["name"] for r in items]); choice.pack(fill="x",padx=12,pady=12)
        entry=tk.Text(win,width=50,height=5); entry.pack(fill="both",expand=True,padx=12)
        def apply():
            i=choice.current()
            if i<0: return
            item=items[i]; op="fill" if item["role"]=="ControlType.Edit" else "click"
            if op=="click" and not messagebox.askyesno("Confirm","Invoke "+item["name"]+"? It may change data.",parent=win): return
            value=entry.get("1.0","end-1c"); win.destroy()
            def run():
                try:
                    _,r=operate(op,item["name"],item["role"],value,identity)
                    self.events.put(("browser_error","Text verified." if r.get("verified") else "Inspect the result before repeating."))
                except Exception: self.events.put(("browser_error","Action stopped or uncertain; inspect the app."))
            self.root.after(3000,lambda:threading.Thread(target=run,daemon=True).start())
        ttk.Button(win,text="Switch back and apply in 3 seconds",command=apply).pack(pady=8)

    def _settings(self):
        p=self.page_frame("Settings")
        p.grid_columnconfigure(0,weight=1)
        shell=frame(p); shell.pack(fill="both",expand=True)
        canvas=tk.Canvas(shell,bg=BG,highlightthickness=0); canvas.pack(side="left",fill="both",expand=True)
        scroll=ttk.Scrollbar(shell,orient="vertical",command=canvas.yview); scroll.pack(side="right",fill="y")
        canvas.configure(yscrollcommand=scroll.set)
        c=frame(canvas); slot=canvas.create_window((0,0),window=c,anchor="nw")
        c.bind("<Configure>",lambda _:canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",lambda e:canvas.itemconfigure(slot,width=e.width))
        def wheel(e):
            if self.page=="Settings": canvas.yview_scroll(-int(e.delta/120),"units")
        self.root.bind_all("<MouseWheel>",wheel,add="+")
        label(c,"Local intelligence",size=16,weight="bold").pack(anchor="w",pady=(0,8))
        row=frame(c); row.pack(fill="x")
        label(row,"Text model",width=13,anchor="w").pack(side="left")
        self.model_entry=tk.StringVar(value=self.store.get("model","qwen3:4b"))
        self.model_list=[]
        self.model_combo=ttk.Combobox(row,textvariable=self.model_entry,width=24)
        self.model_combo.pack(side="left",fill="x",expand=True)
        button(row,"Save / check",self.save_models,True).pack(side="left",padx=(8,0))
        row=frame(c); row.pack(fill="x",pady=8)
        label(row,"Vision model",width=13,anchor="w").pack(side="left")
        self.vision_entry=tk.StringVar(value=self.store.get("vision_model","qwen3-vl:4b-instruct"))
        ttk.Entry(row,textvariable=self.vision_entry).pack(side="left",expand=True,fill="x")
        self.model_detail=label(c,"Ollama status pending",color=CYAN,wraplength=600,justify="left")
        self.model_detail.pack(anchor="w",pady=5)
        ttk.Checkbutton(c,text="Prefer faster answers (skip model thinking when supported)",variable=self.fast,command=lambda:self.store.set("fast_answers",self.fast.get())).pack(anchor="w")
        self.tool_fallback=tk.BooleanVar(value=self.store.get("tool_fallback",False))
        ttk.Checkbutton(c,text="Allow another installed local model for tool tasks if needed",
            variable=self.tool_fallback,command=lambda:self.store.set("tool_fallback",self.tool_fallback.get())).pack(anchor="w")
        label(c,"Ollama connects only at 127.0.0.1. Install or start Ollama separately; no cloud provider or API key is required.",color=MUTED,wraplength=580,justify="left").pack(anchor="w",pady=(0,12))
        label(c,"Optional hosted model",size=16,weight="bold").pack(anchor="w",pady=8)
        self.provider=tk.StringVar(value=self.store.get("provider","local"))
        self.hosted_model=tk.StringVar(value=self.store.get("hosted_model","gpt-4.1-mini"))
        self.hosted_context=tk.BooleanVar(value=self.store.get("hosted_context",False))
        row=frame(c); row.pack(fill="x")
        ttk.Combobox(row,textvariable=self.provider,values=("local","hosted"),state="readonly",width=10).pack(side="left")
        ttk.Entry(row,textvariable=self.hosted_model).pack(side="left",fill="x",expand=True,padx=6)
        button(row,"Save provider",self.save_provider).pack(side="left")
        ttk.Checkbutton(c,text="Allow local memory and conversation context to be sent to hosted provider",variable=self.hosted_context).pack(anchor="w")
        label(c,"Hosted OpenAI requests require OPENAI_API_KEY in the app environment. Hosted requests may incur charges. Vision and tools remain local.",color=MUTED,wraplength=580,justify="left").pack(anchor="w",pady=4)
        ttk.Separator(c).pack(fill="x",pady=5)
        label(c,"Startup and voice",size=16,weight="bold").pack(anchor="w",pady=8)
        self.startup=tk.BooleanVar(value=startup_enabled())
        ttk.Checkbutton(c,text="Start JARVIS when I sign in to Windows",variable=self.startup,command=self.toggle_startup).pack(anchor="w")
        ttk.Checkbutton(c,text="Listen locally for Hey JARVIS (microphone stays active until switched off)",variable=self.wake_enabled,command=self.toggle_wake).pack(anchor="w")
        for text,var,key in [
            ("Continue running when I close the window",self.background,"background"),
            ("Read completed answers aloud",self.voice,"voice"),
            ("Animate the activity indicator",self.motion,"motion")]:
            ttk.Checkbutton(c,text=text,variable=var,command=lambda k=key,v=var:self.store.set(k,v.get())).pack(anchor="w")
        tk.Label(c,textvariable=self.hotkey_status,bg=BG,fg=CYAN,font=(FONT,9),wraplength=580,justify="left").pack(anchor="w",pady=4)
        label(c,"Use Talk in Command center for push-to-talk. Speech needs a Windows speech language and microphone.",color=MUTED,wraplength=580,justify="left").pack(anchor="w",pady=(5,12))
        ttk.Separator(c).pack(fill="x",pady=5)
        label(c,"Quiet screen context",size=16,weight="bold").pack(anchor="w",pady=8)
        ttk.Checkbutton(c,text="Opt in to quiet active-window awareness",variable=self.monitor,command=self.toggle_monitor).pack(anchor="w")
        row=frame(c); row.pack(fill="x")
        label(row,"Title sampling interval (seconds)").pack(side="left")
        ttk.Combobox(row,values=("1","3"),textvariable=self.screen_interval,state="readonly",width=4).pack(side="left",padx=8)
        self.screen_interval.trace_add("write",lambda *_:self.store.set("screen_interval",int(self.screen_interval.get())))
        ttk.Checkbutton(c,text="Read accessible labels in supported local apps",variable=self.semantic,command=self.toggle_semantic).pack(anchor="w")
        ttk.Checkbutton(c,text="Defer scheduled AI work when on battery or power is unknown",variable=self.battery_guard,command=lambda:self.store.set("battery_guard",self.battery_guard.get())).pack(anchor="w")
        label(c,"No recording, screenshots, routine speech or change notifications. Optional accessible labels are limited to Calculator, Notepad and Paint; editable content is excluded. Attach recent context manually; replies are saved locally.",color=MUTED,wraplength=585,justify="left").pack(anchor="w",pady=5)
        label(c,"Additional app names or title words to exclude (comma-separated)",color=MUTED,wraplength=580,justify="left").pack(anchor="w")
        row=frame(c); row.pack(fill="x",pady=(4,8))
        self.exclusions=tk.StringVar(value=", ".join(self.store.get("exclusions",[])))
        ttk.Entry(row,textvariable=self.exclusions).pack(side="left",fill="x",expand=True)
        button(row,"Save",self.save_exclusions).pack(side="left",padx=(6,0))
        ttk.Separator(c).pack(fill="x",pady=5)
        label(c,"Diagnostics",size=16,weight="bold").pack(anchor="w",pady=8)
        label(c,"Version "+__version__+" · independent desktop runtime\nData and startup log: "+str(self.store.root),color=MUTED,wraplength=580,justify="left").pack(anchor="w")
        row=frame(c); row.pack(fill="x",pady=12)
        button(row,"Open data folder",self.open_data).pack(side="left")
        button(row,"Quit JARVIS",self.quit).pack(side="right")
        label(c,"Manual updates only. No signed update feed is configured.",color=MUTED,size=9).pack(anchor="w",pady=(0,8))

    def save_provider(self):
        from .providers import Hosted
        try:
            Hosted(self.hosted_model.get().strip())
            if self.provider.get()=="hosted" and not messagebox.askyesno("Enable hosted provider?","Your messages will be sent to OpenAI and may incur charges. Local context is sent only if separately enabled.",parent=self.root): return
            if self.hosted_context.get() and not messagebox.askyesno("Share local context?","Allow saved facts and conversation history to be sent to the hosted provider?",parent=self.root): return
            for k,v in (("provider",self.provider.get()),("hosted_model",self.hosted_model.get().strip()),("hosted_context",self.hosted_context.get())): self.store.set(k,v)
            self.model_var.set("Hosted · "+self.hosted_model.get() if self.provider.get()=="hosted" else "Local · "+self.store.get("model","qwen3:4b"))
        except Exception as e: messagebox.showerror("Provider settings",str(e),parent=self.root)

    def save_models(self):
        try:
            text=self.model_entry.get().strip(); vision=self.vision_entry.get().strip()
            Ollama(text); Ollama(vision)
            self.store.set("model",text); self.store.set("vision_model",vision)
            self.model_generation+=1; self.probe_models()
        except Exception as e: messagebox.showerror("Invalid model",str(e),parent=self.root)

    def toggle_startup(self):
        try: set_startup(self.startup.get())
        except OSError as e:
            self.startup.set(startup_enabled())
            messagebox.showerror("Startup setting",str(e),parent=self.root)

    def toggle_semantic(self):
        self.store.set("semantic_screen",self.semantic.get())
        self.screen_generation+=1; self.screen=None; self.last_semantic=0
        self.clear_attachment()

    def toggle_monitor(self):
        self.store.set("screen",self.monitor.get())
        self.screen=None; self.screen_generation+=1; self.next_screen=0; self.last_semantic=0; self.clear_attachment()
        self.screen_var.set("Screen context on · quiet" if self.monitor.get() else "Screen context off")

    def save_exclusions(self):
        terms=[s.strip()[:100] for s in self.exclusions.get().split(",") if s.strip()][:50]
        self.store.set("exclusions",terms)
        self.screen_generation+=1; self.screen=None; self.last_semantic=0; self.clear_attachment()

    def open_data(self):
        if os.name=="nt": os.startfile(str(self.store.root))
        else: messagebox.showinfo("Data folder",str(self.store.root),parent=self.root)

    def hide(self):
        if self.background.get() and self.tray.ready: self.root.withdraw()
        else: self.root.iconify()

    def close_window(self):
        if self.background.get(): self.hide()
        else: self.quit()

    def restore(self):
        self.root.deiconify(); self.root.lift(); self.root.focus_force()

    def quit(self):
        if self.worker.active and not messagebox.askyesno("Quit JARVIS","Pause the current task and quit?",parent=self.root): return
        self.shutdown()

    def shutdown(self):
        if self.closed: return
        self.closed=True
        if self.worker.active:
            self.worker.stop()
            r=self.store.job(self.worker.active)
            self.store.transition(r["id"],"running","paused","Application exited",r["result"])
        self.speech.stop()
        self.wake.stop()
        self.tray.stop(); self.hotkeys.stop()
        self.store.close()
        self.root.destroy()
