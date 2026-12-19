"""Real Windows UIA against a synthetic WinForms target. No user desktop input."""
import ctypes
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from jarvis_app.browser import request
from jarvis_app.control import operate

FORM=r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
$f=New-Object System.Windows.Forms.Form
$f.Text='JARVIS controls fixture'; $f.Width=500; $f.Height=320
$t=New-Object System.Windows.Forms.TextBox
$t.AccessibleName='Notes'; $t.Name='Notes'; $t.Multiline=$true; $t.Width=350; $t.Height=100
$f.Controls.Add($t)
$p=New-Object System.Windows.Forms.TextBox
$p.AccessibleName='Password'; $p.UseSystemPasswordChar=$true; $p.Top=130
$f.Controls.Add($p)
$l=New-Object System.Windows.Forms.Label
$l.Text='Notes'; $l.Width=120; $l.Top=0
$t.Top=25; $t.TabIndex=1; $l.TabIndex=0
$f.Controls.Add($l)
$f.StartPosition='CenterScreen'; $f.TopMost=$true
$f.Add_Shown({[IO.File]::WriteAllText($env:JARVIS_CONTROL_READY,$f.Handle.ToInt64().ToString())})
[void]$f.ShowDialog()
"""
def main():
    if os.name!="nt": raise SystemExit("Windows required")
    with tempfile.TemporaryDirectory() as d:
        marker=Path(d)/"ready"
        exe=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        p=subprocess.Popen([str(exe),"-NoProfile","-NonInteractive","-Command",FORM],
          env=dict(os.environ,JARVIS_CONTROL_READY=str(marker)),creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            end=time.monotonic()+15
            while not marker.exists() and p.poll() is None and time.monotonic()<end: time.sleep(.1)
            assert marker.exists(),"Fixture did not open"
            time.sleep(1)
            hwnd=int(marker.read_text()); info={"hwnd":hwnd,"pid":p.pid,"process":"notepad.exe"}
            details=lambda:("ok","fixture",info)
            ident,data=operate(details=details)
            field=next((x["name"] for x in data["items"] if x["role"]=="ControlType.Edit"),None)
            assert field,data
            assert not any(x["name"]=="Password" for x in data["items"]),data
            value=("Line one\nLine two — test\n"*80)
            _,r=operate("fill",field,"ControlType.Edit",value,ident,details=details)
            assert r["verified"],r
            # Exercise browser UIA protocol against the same synthetic window.
            from jarvis_app.native_control import controls
            r=controls(hwnd,p.pid,"fill","Text field 1","ControlType.Edit",value+"end")
            assert r["verified"],r
            print("Live WinForms UIA: long text readback, password exclusion, browser protocol fixture passed")
        finally:
            p.terminate(); p.wait(timeout=5)
if __name__=="__main__": main()
