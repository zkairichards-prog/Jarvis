"""Explicit Windows browser UI Automation. Never read editable values except browser origin.

Targets are revalidated in the same UIA process before any operation. Browser
accessibility exposure varies; unavailable or ambiguous targets fail closed.
"""
import json
import os
from urllib.parse import urlsplit
from .desktop import _powershell, foreground_details

BROWSERS={"chrome.exe","msedge.exe","firefox.exe"}
SCRIPT=r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
[Console]::InputEncoding=[System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$req=[Console]::In.ReadToEnd() | ConvertFrom-Json
$root=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]([long]$req.hwnd))
if ($root.Current.ProcessId -ne [int]$req.pid) { throw 'Stale window' }
$walker=[System.Windows.Automation.TreeWalker]::ControlViewWalker
$q=[System.Collections.Generic.Queue[object]]::new(); $q.Enqueue($root)
$tabs=@(); $fields=@(); $buttons=@(); $controls=@(); $addresses=@(); $nodes=0
while ($q.Count -gt 0 -and $nodes -lt 1800) {
  $n=$q.Dequeue(); $nodes++; $c=$n.Current
  $role=$c.ControlType.ProgrammaticName
  if ($c.IsPassword) { continue }
  $name=[string]$c.Name
  if ($role -eq 'ControlType.TabItem' -and !$c.IsOffscreen) { $tabs+=@{name=$name.Substring(0,[Math]::Min(160,$name.Length));node=$n} }
  if ($role -eq 'ControlType.Edit' -and !$c.IsOffscreen) {
    if ($name -in @('Address and search bar','Search or enter web address','Search with Google or enter address','Search or enter address')) {
      try { $v=$n.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern).Current.Value; $addresses+=@($v) } catch {}
    } elseif ($name -and $name -notmatch '(?i)password|passcode|verification|security code|one.time|credit card|api.key|token|credential') {
      $fields+=@{name=$name.Substring(0,[Math]::Min(160,$name.Length));node=$n}
    }
  }
  if ($role -eq 'ControlType.Button' -and !$c.IsOffscreen -and $c.IsEnabled -and $name -and $name.Length -le 160) {
    $controls+=@{name=$name;node=$n}
  }
  if ($role -eq 'ControlType.Button' -and !$c.IsOffscreen -and
      $name -in @('Stop generating','Stop streaming','Copy response','Copy','Regenerate response','Retry')) { $buttons+=@($name) }
  $child=$walker.GetFirstChild($n); $count=0
  while ($null -ne $child -and $count -lt 100 -and $q.Count -lt 1800) {
    $q.Enqueue($child); $count++; $child=$walker.GetNextSibling($child)
  }
}
if ($q.Count -gt 0 -or $nodes -ge 1800) { throw 'Accessibility tree exceeds limit' }
if ($req.op -eq 'read') {
  $docs=@(); $walker2=[System.Windows.Automation.TreeWalker]::ControlViewWalker
  $queue2=[Collections.Generic.Queue[object]]::new(); $queue2.Enqueue($root); $seen=0
  while ($queue2.Count -gt 0 -and $seen -lt 1800) {
    $n=$queue2.Dequeue(); $seen++; $c=$n.Current
    if ($c.IsPassword -or $c.IsOffscreen) { continue }
    $role=$c.ControlType.ProgrammaticName
    if ($role -eq 'ControlType.Edit' -or $role -eq 'ControlType.ComboBox') { continue }
    if ($role -eq 'ControlType.Document') {
      try {
        $p=$n.GetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern)
        $docs+=@($p.DocumentRange.GetText(6000))
      } catch {}
      continue
    }
    $child=$walker2.GetFirstChild($n); $j=0
    while ($null -ne $child -and $j -lt 80 -and $queue2.Count -lt 1800) {
      $queue2.Enqueue($child); $j++; $child=$walker2.GetNextSibling($child)
    }
  }
  @{documents=@($docs)} | ConvertTo-Json -Depth 3 -Compress; exit
}
if ($req.op -eq 'select') {
  $matches=@($tabs | Where-Object { $_.name -ceq $req.name })
  if ($matches.Count -ne 1) { throw 'Ambiguous or stale tab' }
  $matches[0].node.GetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern).Select()
  @{ok=$true} | ConvertTo-Json -Compress; exit
}
if ($req.op -eq 'click') {
  $matches=@($controls | Where-Object { $_.name -ceq $req.name })
  if ($matches.Count -ne 1) { throw 'Ambiguous or stale button' }
  $n=$matches[0].node
  if (!$n.Current.IsEnabled -or $n.Current.IsPassword) { throw 'Unavailable button' }
  $n.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
  @{ok=$true} | ConvertTo-Json -Compress; exit
}
if ($req.op -eq 'fill') {
  $matches=@($fields | Where-Object { $_.name -ceq $req.name })
  if ($matches.Count -ne 1 -or !$req.name) { throw 'Ambiguous or stale field' }
  $n=$matches[0].node
  if ($n.Current.IsPassword -or $n.Current.Name -match '(?i)password|passcode|verification|security code|one.time|credit card|api.key|token|credential' -or !$n.Current.IsEnabled) { throw 'Private or disabled field' }
  $p=$n.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
  if ($p.Current.IsReadOnly) { throw 'Read-only field' }
  $p.SetValue([string]$req.text)
  @{ok=($p.Current.Value -ceq [string]$req.text)} | ConvertTo-Json -Compress; exit
}
# Only return origin, never full address, query, or editable values.
$origins=@()
foreach ($a in $addresses) {
  try { $u=[Uri]$a; if ($u.IsAbsoluteUri -and $u.Scheme -eq 'https') { $origins+=($u.Scheme+'://'+$u.Host) } } catch {}
}
@{tabs=@($tabs | ForEach-Object { $_.name });fields=@($fields | ForEach-Object { $_.name });controls=@($controls | ForEach-Object { $_.name });origins=$origins;signals=$buttons} | ConvertTo-Json -Depth 4 -Compress
"""

def request(info,op="inspect",name="",text=""):
    if info["process"].casefold() not in BROWSERS: raise PermissionError("Select a supported browser window.")
    if op not in {"inspect","read","select","fill","click"} or len(name)>160 or len(text)>16000: raise ValueError("Invalid browser action.")
    env=dict(os.environ)
    data={"hwnd":int(info["hwnd"]),"pid":int(info["pid"]),"op":op,"name":name,"text":text}
    result=_powershell(SCRIPT,input=json.dumps(data),capture_output=True,encoding="utf-8",timeout=15,env=env)
    return json.loads(result.stdout)

def foreground_action(op,name="",text="",expected=None):
    state,title,info=foreground_details()
    if state!="ok" or not info or info["process"].casefold() not in BROWSERS:
        raise PermissionError("Bring the supported browser window to the foreground first.")
    identity=(info["hwnd"],info["pid"],title)
    if expected is not None and identity!=expected: raise PermissionError("Browser window changed; inspect it again.")
    result=request(info,op,name,text)
    if foreground_details()!=(state,title,info): raise PermissionError("Window changed; verify the outcome before retrying.")
    if op=="read":
        from .screen import safe_text
        result={"documents":[safe_text(x) for x in (result.get("documents") or []) if isinstance(x,str)]}
    return identity,result

class CompletionWatch:
    """Require observed busy then stable finished signals. Never clicks or focuses."""
    def __init__(self,limit=600):
        self.limit=limit; self.started=None; self.info=None; self.busy=False; self.stable=0; self.done=False
    def start(self,info,now):
        if info["process"].casefold() not in BROWSERS: raise ValueError("Unsupported browser.")
        self.info=dict(info); self.started=now; self.busy=False; self.stable=0; self.done=False
    def stop(self):
        self.info=None
    def observe(self,snapshot,now):
        if not self.info or self.done: return "stopped"
        if now-self.started>self.limit: self.stop(); return "timeout"
        if snapshot.get("origins")!=["https://chatgpt.com"]:
            self.stop(); return "access unavailable"
        signals=set(snapshot.get("signals",[]))
        if signals & {"Stop generating","Stop streaming"}:
            self.busy=True; self.stable=0; return "watching"
        if self.busy and signals & {"Copy response","Regenerate response"}:
            self.stable+=1
            if self.stable>=2:
                self.done=True; return "finished"
        else: self.stable=0
        return "waiting for reliable completion"


def browser_windows():
    """Enumerate supported top-level windows without activating them."""
    if os.name!="nt": return []
    import ctypes
    from ctypes import wintypes as w
    u=ctypes.windll.user32; k=ctypes.windll.kernel32
    u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,ctypes.c_int]
    u.GetWindowThreadProcessId.argtypes=[w.HWND,ctypes.POINTER(w.DWORD)]
    u.IsWindowVisible.argtypes=[w.HWND]
    k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD]; k.OpenProcess.restype=w.HANDLE
    k.QueryFullProcessImageNameW.argtypes=[w.HANDLE,w.DWORD,w.LPWSTR,ctypes.POINTER(w.DWORD)]
    k.CloseHandle.argtypes=[w.HANDLE]
    callback=ctypes.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
    u.EnumWindows.argtypes=[callback,w.LPARAM]
    from pathlib import PureWindowsPath
    found=[]
    def visit(hwnd,_):
        if not u.IsWindowVisible(hwnd): return True
        title=ctypes.create_unicode_buffer(513); u.GetWindowTextW(hwnd,title,len(title))
        pid=w.DWORD(); u.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
        h=k.OpenProcess(0x1000,False,pid.value)
        if not h: return True
        try:
            buf=ctypes.create_unicode_buffer(32768); n=w.DWORD(len(buf))
            if k.QueryFullProcessImageNameW(h,0,buf,ctypes.byref(n)):
                process=PureWindowsPath(buf.value).name.casefold()
                if process in BROWSERS and title.value:
                    found.append({"hwnd":int(hwnd),"pid":pid.value,"process":process,"title":title.value})
        finally: k.CloseHandle(h)
        return True
    cb=callback(visit); u.EnumWindows(cb,0)
    return found
