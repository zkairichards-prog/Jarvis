"""Power-aware scheduling and read-only host status; no system mutations."""
import ctypes
import os
import time

def power_status():
    if os.name!="nt": return {"ac":None,"percent":None,"saver":None}
    class Power(ctypes.Structure):
        _fields_=[("ac",ctypes.c_ubyte),("flags",ctypes.c_ubyte),("percent",ctypes.c_ubyte),
                  ("saver",ctypes.c_ubyte),("remaining",ctypes.c_uint32),("full",ctypes.c_uint32)]
    p=Power()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(p)): return {"ac":None,"percent":None,"saver":None}
    return {"ac":bool(p.ac) if p.ac in (0,1) else None,"percent":p.percent if p.percent<=100 else None,"saver":bool(p.saver)}

def budget(power):
    if power.get("ac") is True and not power.get("saver"): return {"auto":True,"semantic_seconds":10}
    if power.get("saver") or (power.get("ac") is False and (power.get("percent") is None or power["percent"]<=20)):
        return {"auto":False,"semantic_seconds":60}
    return {"auto":False,"semantic_seconds":30}

def cpu_load():
    if os.name!="nt": return None
    from ctypes import wintypes
    def sample():
        values=[wintypes.FILETIME() for _ in range(3)]
        if not ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(v) for v in values)): return None
        return [(v.dwHighDateTime<<32)|v.dwLowDateTime for v in values]
    a=sample(); time.sleep(.15); b=sample()
    if not a or not b: return None
    idle,kernel,user=(y-x for x,y in zip(a,b))
    total=kernel+user
    return max(0,min(100,round(100*(total-idle)/total))) if total>0 else None

def status():
    power=power_status()
    result={"logical_processors":os.cpu_count(),"power":power,"cpu_load_percent":cpu_load()}
    if os.name=="nt":
        class Memory(ctypes.Structure):
            _fields_=[("length",ctypes.c_ulong),("load",ctypes.c_ulong)]+[(n,ctypes.c_ulonglong) for n in ("total","available","page_total","page_available","virtual_total","virtual_available","virtual_extended")]
        m=Memory(); m.length=ctypes.sizeof(m)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)):
            result.update(memory_total_mb=m.total//1048576,memory_available_mb=m.available//1048576,memory_load_percent=m.load)
    return result
