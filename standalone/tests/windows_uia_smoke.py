"""Live Windows accessibility integration, using a separate synthetic WinForms target."""
import ctypes
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from jarvis_app.screen import scan_uia,native_labels

FORM=r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
$f=New-Object System.Windows.Forms.Form
$f.Text='JARVIS test target'; $f.Width=420; $f.Height=230; $f.StartPosition='CenterScreen'; $f.TopMost=$true
$l=New-Object System.Windows.Forms.Label
$l.Text='Build completed'; $l.Width=300; $l.Top=30
$f.Controls.Add($l)
$b=New-Object System.Windows.Forms.Button
$b.Text='Build completed'; $b.Width=220; $b.Top=120
$f.Controls.Add($b)
if ($env:JARVIS_UIA_SECRET -eq 'yes') {
    $t=New-Object System.Windows.Forms.TextBox
    $t.Top=70; $t.Width=300; $t.UseSystemPasswordChar=$true; $t.Text='fixture secret'
    $f.Controls.Add($t)
}
$f.Add_Shown({[System.IO.File]::WriteAllText($env:JARVIS_UIA_READY,($f.Handle.ToInt64().ToString()))})
[void]$f.ShowDialog()
"""
def run_case(secret):
    with tempfile.TemporaryDirectory() as d:
        marker=Path(d)/"handle.txt"
        env=dict(os.environ,JARVIS_UIA_READY=str(marker),JARVIS_UIA_SECRET="yes" if secret else "no")
        exe=Path(os.environ["SystemRoot"])/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
        p=subprocess.Popen([str(exe),"-NoProfile","-NonInteractive","-Command",FORM],env=env,creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            deadline=time.monotonic()+12
            while not marker.exists() and time.monotonic()<deadline and p.poll() is None: time.sleep(.1)
            assert marker.exists(),"Target did not open"
            hwnd=int(marker.read_text())
            time.sleep(.8)
            from ctypes import wintypes
            pid=wintypes.DWORD()
            ctypes.windll.user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
            ctypes.windll.user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            assert pid.value==p.pid,(pid.value,p.pid)
            native=native_labels(hwnd,pid.value)
            print("Native control fixture:",native,flush=True)
            result=scan_uia(hwnd,pid.value)
            if secret: assert result is None, result
            else: assert result and "Build completed" in result["text"] and result["status"]=="complete",result
        finally:
            p.terminate(); p.wait(timeout=5)

if __name__=="__main__":
    if os.name!="nt": raise SystemExit("Windows required")
    run_case(False); run_case(True)
    print("Native Windows UIA: visible text and password exclusion passed")
