"""Explicit foreground Windows UIA controls. No raw keyboard injection or password access."""
import json
from .desktop import foreground_details, _powershell

SUPPORTED={"notepad.exe","calculatorapp.exe","calculator.exe","calc.exe","mspaint.exe","paint.exe","explorer.exe"}
SCRIPT=r"""
$ErrorActionPreference='Stop'
[Console]::InputEncoding=[Text.UTF8Encoding]::new($false)
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$r=[Console]::In.ReadToEnd() | ConvertFrom-Json
$root=[System.Windows.Automation.AutomationElement]::FromHandle([IntPtr]([long]$r.hwnd))
if ($root.Current.ProcessId -ne [int]$r.pid) { throw 'Stale window' }
$w=[System.Windows.Automation.TreeWalker]::RawViewWalker
$q=[Collections.Generic.Queue[object]]::new(); $q.Enqueue($root)
$items=@(); $count=0
while ($q.Count -gt 0 -and $count -lt 500) {
 $n=$q.Dequeue(); $count++; $c=$n.Current
 if ($c.IsPassword) { continue }
 $role=$c.ControlType.ProgrammaticName
 $name=[string]$c.Name
 if ($name -and $name.Length -le 160 -and
     $name -notmatch '(?i)password|credential|token|verification|security code|credit card|api.key') {
   if ($role -in @('ControlType.Button','ControlType.Edit','ControlType.MenuItem','ControlType.ListItem','ControlType.Text')) {
     $items+=@{name=$name;role=$role;node=$n}
   }
 }
 $child=$w.GetFirstChild($n); $i=0
 while ($null -ne $child -and $i -lt 60 -and $q.Count -lt 500) {
   $q.Enqueue($child); $i++; $child=$w.GetNextSibling($child)
 }
}
if ($q.Count -gt 0 -or $count -ge 500) { throw 'Tree exceeds limit' }
if ($r.op -eq 'read') {
 @{items=@($items | ForEach-Object { @{name=$_.name;role=$_.role} })} | ConvertTo-Json -Depth 4 -Compress
 exit
}
$matches=@($items | Where-Object { $_.name -ceq $r.name -and $_.role -ceq $r.role })
if ($matches.Count -ne 1) { throw 'Ambiguous target' }
$n=$matches[0].node
if (!$n.Current.IsEnabled -or $n.Current.IsPassword) { throw 'Unavailable target' }
if ($r.op -eq 'fill' -and $r.role -eq 'ControlType.Edit') {
 $p=$n.GetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern)
 if ($p.Current.IsReadOnly) { throw 'Read only' }
 $p.SetValue([string]$r.text)
 @{verified=($p.Current.Value -ceq [string]$r.text)} | ConvertTo-Json -Compress
} elseif ($r.op -eq 'click' -and $r.role -in @('ControlType.Button','ControlType.MenuItem')) {
 $n.GetCurrentPattern([System.Windows.Automation.InvokePattern]::Pattern).Invoke()
 @{verified=$false} | ConvertTo-Json -Compress
} else { throw 'Unsupported action' }
"""

def operate(op="read",name="",role="",text="",expected=None,details=foreground_details,runner=_powershell):
    state,title,info=details()
    if state!="ok" or not info or info["process"].casefold() not in SUPPORTED:
        raise PermissionError("Bring a supported non-private desktop app to the foreground.")
    identity=(info["hwnd"],info["pid"],title)
    if expected is not None and expected!=identity: raise PermissionError("Window changed; inspect again.")
    if op not in {"read","fill","click"} or len(name)>160 or len(text)>16000:
        raise ValueError("Invalid desktop action.")
    if op=="fill" and role!="ControlType.Edit": raise PermissionError("Only editable fields can be filled.")
    payload={"hwnd":info["hwnd"],"pid":info["pid"],"op":op,"name":name,"role":role,"text":text}
    # Native WinForms/Win32 controls can lack a usable UIA value pattern.
    # Prefer the native bounded fallback when it exposes editable controls.
    if runner is _powershell:
        from .native_control import controls
        native=controls(info["hwnd"],info["pid"])
        if native["items"] and (op=="read" or name.startswith("Text field ")):
            data=native if op=="read" else controls(info["hwnd"],info["pid"],op,name,role,text)
            if details()!=(state,title,info): raise PermissionError("Window changed; inspect outcome.")
            return identity,data
    result=runner(SCRIPT,input=json.dumps(payload),capture_output=True,encoding="utf-8",timeout=15)
    if details()!=(state,title,info): raise PermissionError("Window changed; inspect outcome before retrying.")
    data=json.loads(result.stdout)
    if not data.get("items") and op=="read" or name.startswith("Text field "):
        from .native_control import controls
        data=controls(info["hwnd"],info["pid"],op,name,role,text)
    return identity,data
