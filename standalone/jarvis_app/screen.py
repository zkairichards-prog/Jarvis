"""Quiet, local accessibility snapshots. Never collects editable field values.

Inspired by legacy screen-policy.mjs and screen-semantics.mjs (AGPL-3.0).
The independent implementation uses Windows UI Automation directly through
the OS .NET provider, with bounded traversal and no browser/credential access.
"""
import ctypes
import json
import os
import re
from .desktop import _powershell

# Do not automatically inspect browsers, messaging, games or arbitrary apps.
# A separate explicit file/image attachment remains available.
ALLOWED_PROCESSES={"notepad.exe","calculatorapp.exe","calculator.exe","calc.exe","mspaint.exe","paint.exe"}
SECRET=re.compile(r"password|passcode|one.time|verification code|api.key|secret|access.token|account.number|card.number|credential|security.code|credit.card",re.I)
STATUS=(
 ("error",r"\b(?:error|failed|failure|exception|crashed|could not|unable to)\b"),
 ("blocked",r"\b(?:access denied|permission required|not responding|try again)\b"),
 ("complete",r"\b(?:completed|finished|successfully|success|all tests passed)\b"),
 ("progress",r"\b(?:loading|in progress|installing|building|downloading|processing|running)\b|\b\d{1,3}%"),
)

def safe_text(text):
    lines=[line.strip() for line in str(text).splitlines() if not SECRET.search(line)]
    result=" · ".join(line for line in lines if line)
    result=re.sub(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b","[email]",result,flags=re.I)
    result=re.sub(r"\b(?:\d[ -]?){12,19}\b","[number]",result)
    return re.sub(r"https?://\S+","[web page]",result,flags=re.I)[:1800]

def meaning(text):
    for label,pat in STATUS:
        if re.search(pat,str(text)[:1800],re.I): return label
    return "unknown"

def interpret(raw):
    if not isinstance(raw,dict) or raw.get("private") or not isinstance(raw.get("labels"),list):
        return None
    text=safe_text("\n".join(v[:160] for v in raw["labels"][:60] if isinstance(v,str)))
    return {"text":text,"status":meaning(text),"editable":bool(raw.get("editable"))}

# No user or model text is inserted into the executable script. HWND and PID
# are supplied as numeric environment variables. Skip edit/document subtrees,
# and abort the entire snapshot if a password field is encountered.
UIA_SCRIPT=r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$root=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]([long]$env:JARVIS_UIA_HWND))
$walker=[System.Windows.Automation.TreeWalker]::RawViewWalker
$queue=[System.Collections.Generic.Queue[object]]::new()
$queue.Enqueue($root); $labels=[System.Collections.Generic.List[string]]::new()
$private=$false; $editable=$false; $count=0
while($queue.Count -gt 0 -and $count -lt 120) {
  $node=$queue.Dequeue(); $count++
  $c=$node.Current
  if($c.ProcessId -ne [int]$env:JARVIS_UIA_PID) { continue }
  if($c.IsPassword) { $private=$true; break }
  $role=$c.ControlType.ProgrammaticName
  if($role -in @('ControlType.Edit','ControlType.Document','ControlType.ComboBox')) {
    $editable=$true
    continue
  }
  if(-not $c.IsOffscreen -and $role -in @('ControlType.Text','ControlType.Button','ControlType.MenuItem','ControlType.TabItem','ControlType.StatusBar','ControlType.ProgressBar','ControlType.CheckBox','ControlType.RadioButton','ControlType.HeaderItem','ControlType.Custom')) {
    if($c.Name -and $labels.Count -lt 60) { $labels.Add($c.Name.Substring(0,[Math]::Min(160,$c.Name.Length))) }
  }
  $child=$walker.GetFirstChild($node); $siblings=0
  while($null -ne $child -and $siblings -lt 40 -and $queue.Count -lt 120) {
    $queue.Enqueue($child); $siblings++
    $child=$walker.GetNextSibling($child)
  }
}
@{private=$private;editable=$editable;labels=$labels.ToArray()} | ConvertTo-Json -Compress -Depth 3
"""

def native_labels(hwnd,pid):
    """Read only known label/button classes; never retrieve edit values."""
    if os.name!="nt": return None
    from ctypes import wintypes
    user=ctypes.windll.user32
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetClassNameW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.IsWindowVisible.argtypes=[wintypes.HWND]
    user.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int]
    user.GetWindowLongW.restype=ctypes.c_long
    user.SendMessageTimeoutW.argtypes=[wintypes.HWND,wintypes.UINT,wintypes.WPARAM,wintypes.LPARAM,wintypes.UINT,wintypes.UINT,ctypes.POINTER(ctypes.c_size_t)]
    user.SendMessageTimeoutW.restype=ctypes.c_void_p
    callback=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user.EnumChildWindows.argtypes=[wintypes.HWND,callback,wintypes.LPARAM]
    found=[]; private=False; editable=False; count=0
    def visit(child,_):
        nonlocal private,editable,count
        count+=1
        if count>120: return False
        owner=wintypes.DWORD()
        user.GetWindowThreadProcessId(child,ctypes.byref(owner))
        if owner.value!=pid: return True
        cls=ctypes.create_unicode_buffer(256)
        user.GetClassNameW(child,cls,256)
        name=cls.value.casefold()
        if name in ("edit","richedit","richedit20w","richedit50w") or name.startswith(("windowsforms10.edit.","richedit")):
            editable=True
            if user.GetWindowLongW(child,-16)&0x20:
                private=True; return False
            return True
        if not user.IsWindowVisible(child): return True
        if name in ("static","button") or name.startswith(("windowsforms10.static.","windowsforms10.button.")):
            found.append(child)
        return True
    fn=callback(visit)
    user.EnumChildWindows(hwnd,fn,0)
    if private or count>120: return {"private":True,"labels":[]}
    labels=[]
    for child in found[:40]:
        # Re-check process ownership and class before reading a bounded label.
        owner=wintypes.DWORD(); user.GetWindowThreadProcessId(child,ctypes.byref(owner))
        cls=ctypes.create_unicode_buffer(256); user.GetClassNameW(child,cls,256)
        if owner.value!=pid or not (cls.value.casefold() in ("static","button") or cls.value.casefold().startswith(("windowsforms10.static.","windowsforms10.button."))): continue
        buf=ctypes.create_unicode_buffer(161); result=ctypes.c_size_t()
        if user.SendMessageTimeoutW(child,0x000D,len(buf),ctypes.addressof(buf),2,50,ctypes.byref(result)) and buf.value:
            labels.append(buf.value)
    return {"private":False,"editable":editable,"labels":labels}

def scan_uia(hwnd,pid):
    if os.name!="nt": return None
    native=native_labels(hwnd,pid)
    if native is None or native.get("private"): return None
    env=dict(os.environ,JARVIS_UIA_HWND=str(int(hwnd)),JARVIS_UIA_PID=str(int(pid)))
    result=_powershell(UIA_SCRIPT,env=env,capture_output=True,encoding="utf-8",timeout=8)
    if len(result.stdout)>30000: return None
    raw=json.loads(result.stdout)
    if not isinstance(raw,dict) or raw.get("private"): return None
    # Native static labels complement providers which omit controls from UIA.
    labels=raw.get("labels")
    if not isinstance(labels,list): return None
    raw["labels"]=list(dict.fromkeys(v for v in [*labels,*native["labels"]] if isinstance(v,str)))
    raw["editable"]=bool(raw.get("editable") or native.get("editable"))
    return interpret(raw)

def capture_context(exclusions=(),semantic=False):
    from .desktop import foreground_details
    state,title,info=foreground_details(exclusions)
    if state!="ok": return state,None
    if SECRET.search(title): return "private",None
    if semantic and info["process"].casefold() in ALLOWED_PROCESSES:
        try:
            snapshot=scan_uia(info["hwnd"],info["pid"])
            # Verify exact foreground identity, process and title after the slow call.
            current=foreground_details(exclusions)
            if current!=(state,title,info): return "private",None
            if snapshot is None: return "private",None
            if snapshot["text"]:
                title=safe_text(title)+"\nVisible controls: "+snapshot["text"]
                if snapshot["status"]!="unknown": title+="\nPossible status: "+snapshot["status"]
        except Exception:
            # Failed UIA is not evidence of an unreadable but safe window.
            return "private",None
    return ("ok",safe_text(title)) if safe_text(title) else ("private",None)
