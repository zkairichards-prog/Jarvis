"""Bounded Win32 fallback for native edit/button controls. Never reads edit contents."""
import ctypes
import os

def controls(hwnd,pid,op="read",name="",role="",text=""):
    if os.name!="nt": raise RuntimeError("Windows required")
    from ctypes import wintypes as w
    u=ctypes.windll.user32
    u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
    u.GetClassNameW.argtypes=[w.HWND,w.LPWSTR,ctypes.c_int]
    u.GetWindowLongW.argtypes=[w.HWND,ctypes.c_int]
    u.SendMessageTimeoutW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM,w.UINT,w.UINT,ctypes.POINTER(ctypes.c_size_t)]
    u.SendMessageTimeoutW.restype=ctypes.c_void_p
    cbtype=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    u.EnumChildWindows.argtypes=[w.HWND,cbtype,w.LPARAM]
    found=[]; count=0
    def send(h,msg,wp=0,lp=0):
        result=ctypes.c_size_t()
        if not u.SendMessageTimeoutW(h,msg,wp,lp,2,300,ctypes.byref(result)):
            raise TimeoutError("Control did not respond")
        return result.value
    def visit(h,_):
        nonlocal count
        count+=1
        if count>500: return False
        owner=w.DWORD(); u.GetWindowThreadProcessId(h,ctypes.byref(owner))
        if owner.value!=pid: return True
        buf=ctypes.create_unicode_buffer(256); u.GetClassNameW(h,buf,256)
        cls=buf.value.casefold()
        if cls=="edit" or cls.startswith(("richedit","windowsforms10.edit.")):
            if not u.GetWindowLongW(h,-16)&0x20:
                found.append((h,"ControlType.Edit","Text field "+str(1+sum(r=="ControlType.Edit" for _,r,_ in found))))
        elif cls=="button" or cls.startswith("windowsforms10.button."):
            b=ctypes.create_unicode_buffer(161)
            try:
                send(h,0x000D,len(b),ctypes.addressof(b))
                if b.value: found.append((h,"ControlType.Button",b.value))
            except TimeoutError: pass
        return True
    cb=cbtype(visit); u.EnumChildWindows(hwnd,cb,0)
    if count>500: raise ValueError("Control tree exceeds limit")
    if op=="read": return {"items":[{"role":r,"name":n} for _,r,n in found]}
    matches=[h for h,r,n in found if r==role and n==name]
    if len(matches)!=1: raise PermissionError("Ambiguous control")
    h=matches[0]; owner=w.DWORD(); u.GetWindowThreadProcessId(h,ctypes.byref(owner))
    if owner.value!=pid or not u.IsWindowEnabled(h): raise PermissionError("Stale control")
    if op=="fill" and role=="ControlType.Edit":
        if u.GetWindowLongW(h,-16)&0x20: raise PermissionError("Private field")
        b=ctypes.create_unicode_buffer(text)
        if not send(h,0x000C,0,ctypes.addressof(b)): raise OSError("Text entry failed")
        size=send(h,0x000E)
        if size>16000: return {"verified":False}
        out=ctypes.create_unicode_buffer(size+1)
        send(h,0x000D,len(out),ctypes.addressof(out))
        return {"verified":out.value==text}
    if op=="click" and role=="ControlType.Button":
        send(h,0x00F5)
        return {"verified":False}
    raise PermissionError("Unsupported action")
