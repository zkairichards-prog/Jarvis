"""Explicit, ephemeral local screenshot capture for narrowly supported windows."""
import io
import os
from .desktop import foreground_details
from .screen import scan_uia, ALLOWED_PROCESSES, SECRET

def capture(exclusions=(), details=foreground_details, scan=scan_uia, grab=None):
    state,title,info=details(exclusions)
    if state!="ok" or not info or info["process"].casefold() not in ALLOWED_PROCESSES or SECRET.search(title):
        raise PermissionError("This window is excluded from visual capture.")
    snapshot=scan(info["hwnd"],info["pid"])
    if not snapshot or snapshot.get("editable") or details(exclusions)!=(state,title,info):
        raise PermissionError("Private, editable or changed window; capture stopped.")
    if grab is None:
        if os.name!="nt": raise RuntimeError("Windows is required.")
        import ctypes
        from ctypes import wintypes
        from PIL import ImageGrab
        rect=wintypes.RECT()
        if not ctypes.windll.user32.GetWindowRect(info["hwnd"],ctypes.byref(rect)):
            raise PermissionError("Window bounds unavailable.")
        box=(rect.left,rect.top,rect.right,rect.bottom)
        if box[2]-box[0]>7680 or box[3]-box[1]>4320 or box[2]<=box[0] or box[3]<=box[1]:
            raise ValueError("Invalid window bounds.")
        image=ImageGrab.grab(bbox=box,all_screens=True)
    else:
        image=grab(info)
    if details(exclusions)!=(state,title,info):
        raise PermissionError("Window changed during capture.")
    image.thumbnail((768,768))
    out=io.BytesIO(); image.convert("RGB").save(out,format="JPEG",quality=82)
    return out.getvalue()
