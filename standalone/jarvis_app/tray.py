"""Optional Windows notification area integration. Tk is never called from the tray thread."""
import threading
import logging

class Tray:
    def __init__(self, emit):
        self.emit=emit
        self.icon=None
        self.ready=False
    def start(self):
        try:
            import pystray
            from PIL import Image, ImageDraw
            image=Image.new("RGBA",(64,64),"#0B1220")
            d=ImageDraw.Draw(image)
            d.ellipse((6,6,58,58),outline="#66DBF8",width=3)
            d.ellipse((14,14,50,50),outline="#2F8DCA",width=3)
            d.line((38,19,38,39,30,47,22,42),fill="#E7F1FA",width=4)
            self.icon=pystray.Icon("jarvis",image,"JARVIS — local assistant",pystray.Menu(
                pystray.MenuItem("Open JARVIS",lambda *_:self.emit(("restore",)),default=True),
                pystray.MenuItem("Stop active job",lambda *_:self.emit(("stop",))),
                pystray.MenuItem("Quit JARVIS",lambda *_:self.emit(("quit",)))))
            def setup(icon):
                icon.visible=True
                self.ready=True
            def run():
                try: self.icon.run(setup=setup)
                except Exception:
                    logging.exception("Tray unavailable")
                    self.ready=False
            threading.Thread(target=run,daemon=True,name="jarvis-tray").start()
        except Exception:
            logging.exception("Tray initialization failed")
    def stop(self):
        self.ready=False
        if self.icon:
            try: self.icon.stop()
            except Exception: logging.exception("Tray stop failed")
