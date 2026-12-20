"""Per-user application startup and diagnostics. No elevated privileges."""
import contextlib
import logging
import os
import sys
from pathlib import Path

APP_ID = "com.zkairichards.jarvis.desktop"
RUN_NAME = "JARVIS.Standalone"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"

def data_root():
    base = os.environ.get("LOCALAPPDATA") if os.name == "nt" else os.environ.get("XDG_DATA_HOME")
    return Path(base or Path.home() / ".local" / "share") / "JARVIS"

def configure_logging(root):
    from logging.handlers import RotatingFileHandler
    root.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, handlers=[RotatingFileHandler(root / "startup.log", maxBytes=256000, backupCount=2)],
                        format="%(asctime)s %(levelname)s %(message)s", force=True)

def startup_command():
    if getattr(sys, "frozen", False):
        return '"' + str(Path(sys.executable)) + '" --startup'
    return '"' + sys.executable + '" "' + str(Path(__file__).resolve().parents[1] / "main.py") + '" --startup'

def startup_enabled():
    if os.name != "nt":
        return False
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            val, _ = winreg.QueryValueEx(key, RUN_NAME)
        return val == startup_command()
    except OSError:
        return False

def set_startup(enabled):
    if os.name != "nt":
        raise OSError("Start at login is available on Windows.")
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
        if enabled:
            winreg.SetValueEx(key, RUN_NAME, 0, winreg.REG_SZ, startup_command())
        else:
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteValue(key, RUN_NAME)

class Instance:
    """Windows mutex and OS-backed advisory lock on development hosts."""
    def __init__(self, root, namespace="Desktop"):
        self.handle = None
        self.file = None
        self.already = False
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
            kernel.CreateMutexW.restype = wintypes.HANDLE
            kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            self.handle = kernel.CreateMutexW(None, False, "Local\\JARVIS.Standalone."+namespace)
            if not self.handle:
                raise ctypes.WinError(ctypes.get_last_error())
            self.already = ctypes.get_last_error() == 183
            self.kernel = kernel
        else:
            import fcntl
            root.mkdir(parents=True, exist_ok=True)
            self.file = open(root / "instance.lock", "a")
            try:
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                self.already = True

    def close(self):
        if self.handle:
            self.kernel.CloseHandle(self.handle)
            self.handle = None
        if self.file:
            self.file.close()
            self.file = None

def focus_existing(safe_mode=False):
    """Restore an existing window. Return False if the mutex owner has no window."""
    if os.name != "nt":
        return False
    import ctypes
    from ctypes import wintypes as w
    user=ctypes.WinDLL("user32",use_last_error=True)
    user.FindWindowW.restype=w.HWND
    user.FindWindowW.argtypes=[w.LPCWSTR,w.LPCWSTR]
    user.ShowWindow.argtypes=[w.HWND,ctypes.c_int]
    user.SetForegroundWindow.argtypes=[w.HWND]
    user.IsWindowVisible.argtypes=[w.HWND]
    hwnd=user.FindWindowW(None,"JARVIS — Safe Mode" if safe_mode else "JARVIS — Command Center")
    if not hwnd: return False
    user.ShowWindow(hwnd,9)  # SW_RESTORE also reveals a withdrawn Tk window
    user.SetForegroundWindow(hwnd)
    return bool(user.IsWindowVisible(hwnd))

def startup_notice(message):
    if os.name=="nt":
        import ctypes
        ctypes.windll.user32.MessageBoxW(None,message,"JARVIS startup",0x10)
    else:
        print(message,file=sys.stderr)

def emergency_log(message):
    """Best effort logging even when the normal logging setup fails."""
    try:
        root=data_root(); root.mkdir(parents=True,exist_ok=True)
        with (root/"startup-emergency.log").open("a",encoding="utf-8") as f:
            import datetime
            f.write(str(datetime.datetime.now())+" "+message+"\n")
    except OSError:
        pass

def window_geometry(root):
    """Fit the initial window to the usable work area, not over the taskbar."""
    width,height=root.winfo_screenwidth(),root.winfo_screenheight()
    left,top=0,0
    if os.name=="nt":
        import ctypes
        from ctypes import wintypes
        area=wintypes.RECT()
        user=ctypes.windll.user32
        if user.SystemParametersInfoW(0x30,0,ctypes.byref(area),0):
            left,top=area.left,area.top
            width,height=area.right-area.left,area.bottom-area.top
    w=min(1120,max(800,width-36))
    h=min(740,max(560,height-64))
    x=left+max(0,(width-w)//2)
    y=top+max(0,(height-h)//2)
    return w,h,x,y
