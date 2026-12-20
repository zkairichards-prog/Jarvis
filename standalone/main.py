"""Desktop entry point with a verified window startup and actionable local diagnostics."""
import argparse
import json
import logging
import os
import sys
import tempfile
from pathlib import Path

def smoke():
    from jarvis_app.store import Store
    from jarvis_app.policy import requires_approval
    with tempfile.TemporaryDirectory() as d:
        s=Store(d); s.remember("smoke test"); assert s.memories("smoke")
        j=s.enqueue("test"); assert s.transition(j,"queued","running")
        s.close(); s=Store(d); assert s.jobs()[0]["state"]=="paused"; s.close()
        assert requires_approval("send")

def ui_smoke(path):
    """Exercise the real desktop widgets and queue, with an explicitly fake model."""
    import tkinter as tk
    import time
    from jarvis_app.app import App
    from jarvis_app.store import Store
    class Fixture:
        def capabilities(self): return ["completion","tools"]
        def tool_turn(self,messages,tools,cancel):
            if messages[-1]["role"]=="tool":
                assert '"data": 42' in messages[-1]["content"]
                return {"content":"Tool fixture result: 42."}
            return {"tool_calls":[{"function":{"name":"calculate","arguments":{"expression":"6*7"}}}]}
        def stream(self,messages,cancel,image=None):
            yield "Fixture "
            yield "reply."
    with tempfile.TemporaryDirectory() as d:
        root=tk.Tk()
        store=Store(d)
        with store.db:
            store.db.executemany("INSERT INTO settings VALUES (?,?)",
                [("model",""),("vision_model","not-json"),("screen","null"),("web_tools","[]")])
        app=App(root,store,tray_enabled=False,model_factory=Fixture,auto_tick=False)
        root.update()
        assert root.winfo_viewable()
        assert root.winfo_width()>=800 and root.winfo_height()>=560
        assert app.input.winfo_rooty()+app.input.winfo_height()<root.winfo_rooty()+root.winfo_height()
        assert root.winfo_rooty()+root.winfo_height()<=root.winfo_screenheight()
        assert app.screen_var.get()=="Screen context off"
        for page in app.pages:
            app.nav_buttons[page].invoke(); root.update()
            assert app.page==page
        app.monitor.set(True); app.toggle_monitor()
        assert app.store.get("screen") is True
        app.handle_event(("screen",("ok","Fixture window"),app.screen_generation))
        assert app.screen=="Fixture window"
        app.handle_event(("screen",("private",None),app.screen_generation))
        assert app.screen is None
        app.monitor.set(False); app.toggle_monitor()
        app.show("Command"); root.update()
        app.input.insert("1.0","Test the actual user interface.")
        app.submit()
        deadline=time.monotonic()+8
        while app.worker.active and time.monotonic()<deadline:
            root.update()
            try:
                event=app.events.get_nowait(); app.handle_event(event)
            except __import__("queue").Empty: pass
            time.sleep(.02)
        assert not app.worker.active
        assert "Fixture reply." in app.log.get("1.0","end")
        # Actual Tk queue: second user request must run automatically after the first.
        app.input.insert("1.0","Another task")
        app.submit()
        app.input.insert("1.0","Queued follow-up")
        app.submit()
        deadline=time.monotonic()+8
        while (app.worker.active or app.manual_queue) and time.monotonic()<deadline:
            root.update()
            try: app.handle_event(app.events.get_nowait())
            except __import__("queue").Empty: pass
            time.sleep(.02)
        assert not app.worker.active and not app.manual_queue
        assert app.store.jobs()[0]["state"]=="completed"
        app.show("Tasks"); root.update(); assert len(app.tasks.get_children())==3
        assert all(j["state"]=="completed" for j in app.store.jobs())
        app.show("Command"); root.update()
        app.agent_mode.set(True)
        app.input.insert("1.0","Calculate six times seven using tools")
        app.submit()
        deadline=time.monotonic()+8
        while app.worker.active and time.monotonic()<deadline:
            root.update()
            try: app.handle_event(app.events.get_nowait())
            except __import__("queue").Empty: pass
            time.sleep(.02)
        assert not app.worker.active
        assert "Tool fixture result: 42." in app.log.get("1.0","end")
        assert app.store.jobs()[0]["state"]=="completed"
        assert len(app.store.jobs())==4
        report={"window":root.title(),"size":[root.winfo_width(),root.winfo_height()],
                "pages":list(app.pages),"fixtures":True,"privacy":True,"queue":True,"tools":True}
        try:
            from PIL import ImageGrab
            x,y=root.winfo_rootx(),root.winfo_rooty()
            image=ImageGrab.grab(bbox=(x,y,x+root.winfo_width(),y+root.winfo_height()))
            if image.getextrema() and any(a!=b for a,b in image.convert("RGB").getextrema()):
                image.save(Path(path).with_suffix(".png"))
                report["screenshot"]=True
        except Exception:
            report["screenshot"]=False
        Path(path).write_text(json.dumps(report,indent=2),encoding="utf-8")
        app.shutdown()

def main():
    from jarvis_app.lifecycle import APP_ID, Instance, data_root, configure_logging, focus_existing
    parser=argparse.ArgumentParser()
    parser.add_argument("--smoke",action="store_true")
    parser.add_argument("--ui-smoke")
    parser.add_argument("--ready-file")
    parser.add_argument("--startup",action="store_true")
    parser.add_argument("--safe-mode",action="store_true",help="Open with a separate recovery profile and no tray or global shortcuts")
    parser.add_argument("--diagnostics",action="store_true",help="Open the startup log folder")
    parser.add_argument("--hidden-smoke",action="store_true",help=argparse.SUPPRESS)
    args=parser.parse_args()
    from jarvis_app.lifecycle import emergency_log,startup_notice
    root_path=data_root()
    instance=None
    emergency_log("Launch requested"+(" (safe mode)" if args.safe_mode else ""))
    try:
        if args.diagnostics:
            root_path.mkdir(parents=True,exist_ok=True)
            if os.name=="nt": os.startfile(str(root_path))
            else: print(root_path)
            return 0
        configure_logging(root_path)
        if args.smoke:
            smoke(); return 0
        if args.ui_smoke:
            ui_smoke(args.ui_smoke); return 0
        # Recovery uses a separate database and mutex, so it can open even if
        # the normal instance is stuck or its database is damaged.
        profile=root_path/"recovery" if args.safe_mode else root_path
        instance=Instance(profile, namespace="Recovery" if args.safe_mode else "Desktop")
        if instance.already:
            if not focus_existing(args.safe_mode):
                emergency_log("Existing instance could not be restored")
                startup_notice("JARVIS is already running but its window could not be restored. Quit JARVIS in Task Manager, or use JARVIS Safe Mode from Start.")
                return 1
            return 0
        if os.name=="nt":
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
        import tkinter as tk
        from jarvis_app.app import App
        root=tk.Tk()
        root.withdraw()
        from jarvis_app.store import Store
        app=App(root,store=Store(profile),tray_enabled=False,auto_tick=False)
        # Show the window before optional integrations can initialize.
        if args.safe_mode: root.title("JARVIS — Safe Mode")
        root.deiconify()
        import time
        deadline=time.monotonic()+4
        while time.monotonic()<deadline:
            root.update_idletasks()
            root.update()
            if root.winfo_viewable(): break
            time.sleep(.03)
        if not root.winfo_viewable():
            raise RuntimeError("Desktop window did not become visible.")
        if args.hidden_smoke:
            if not args.ready_file: raise ValueError("Hidden smoke requires a marker.")
            root.withdraw()
        if not args.safe_mode and os.name=="nt":
            def start_integrations():
                app.tray.start(); app.hotkeys.start()
            root.after(700,start_integrations)
        root.after(80,app.poll)
        root.after(100,app.tick)
        root.after(200,app.probe_models)
        logging.info("Main window ready: %sx%s",root.winfo_width(),root.winfo_height())
        if args.ready_file:
            Path(args.ready_file).write_text(json.dumps({"visible":bool(root.winfo_viewable()),"title":root.title(),"version":__import__("jarvis_app").__version__}),encoding="utf-8")
        root.mainloop()
        return 0
    except Exception:
        import traceback
        emergency_log(traceback.format_exc())
        logging.exception("JARVIS failed to start")
        if args.ui_smoke or args.smoke:
            return 1
        msg="JARVIS could not start. See the startup log at:\n"+str(root_path/"startup.log")
        if os.name=="nt":
            import ctypes
            ctypes.windll.user32.MessageBoxW(None,msg,"JARVIS startup error",0x10)
        else: print(msg,file=sys.stderr)
        return 1
    finally:
        if instance: instance.close()

if __name__=="__main__":
    sys.exit(main())
