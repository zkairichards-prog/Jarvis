"""A dedicated Windows message thread; no keyboard hook or logging."""
import os
import threading
import logging

class Hotkeys:
    def __init__(self,emit):
        self.emit=emit; self.thread_id=None; self.ready=False
    def start(self):
        if os.name!="nt": return
        def run():
            import ctypes
            from ctypes import wintypes
            user=ctypes.windll.user32; kernel=ctypes.windll.kernel32
            msg=wintypes.MSG()
            # Create the message queue before publishing the owning thread ID.
            user.PeekMessageW(ctypes.byref(msg),None,0,0,0)
            self.thread_id=kernel.GetCurrentThreadId()
            registered=[]
            try:
                for ident,key,event in [(1,ord("J"),"restore"),(2,ord("X"),"stop")]:
                    # Ctrl+Alt; MOD_NOREPEAT avoids repeated requests.
                    if user.RegisterHotKey(None,ident,0x4003,key): registered.append(ident)
                self.ready=len(registered)==2
                self.emit(("hotkeys",self.ready))
                while user.GetMessageW(ctypes.byref(msg),None,0,0)>0:
                    if msg.message==0x0312 and msg.wParam in registered:
                        self.emit(("restore" if msg.wParam==1 else "stop",))
            except Exception: logging.exception("Hotkey thread failed")
            finally:
                for ident in registered: user.UnregisterHotKey(None,ident)
                self.thread_id=None; self.ready=False
        threading.Thread(target=run,daemon=True,name="jarvis-hotkeys").start()
    def stop(self):
        if self.thread_id and os.name=="nt":
            import ctypes
            ctypes.windll.user32.PostThreadMessageW(self.thread_id,0x0012,0,0)
