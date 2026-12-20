"""Windows integrations that are explicitly invoked or opted in."""
import ctypes
import os
import subprocess
from pathlib import Path

SENSITIVE=("password","sign in","sign-in","login","bank","payment","private","incognito","credential",
           "security","verification","wallet","account recovery","parental","family safety")
APPS={"Notepad":"notepad.exe","Calculator":"calc.exe","File Explorer":"explorer.exe"}

def private_title(title, exclusions=()):
    text=title.casefold()
    return any(s.casefold() in text for s in (*SENSITIVE,*exclusions) if s)

def classify_window(title, process, exclusions=()):
    if not title or not process:
        return "private",None
    if title.startswith("JARVIS") and process.casefold() in {"jarvis.exe","python.exe","pythonw.exe"}:
        return "self",None
    if private_title(title,exclusions) or private_title(process,exclusions):
        return "private",None
    return "ok",title

def foreground_details(exclusions=()):
    if os.name != "nt": return "private",None,None
    from ctypes import wintypes
    user=ctypes.windll.user32
    user.GetForegroundWindow.restype=wintypes.HWND
    hwnd=user.GetForegroundWindow()
    if not hwnd: return "private",None,None
    user.GetWindowTextLengthW.argtypes=[wintypes.HWND]
    user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    n=min(user.GetWindowTextLengthW(hwnd),512)
    buf=ctypes.create_unicode_buffer(n+1)
    user.GetWindowTextW(hwnd,buf,n+1)
    pid=wintypes.DWORD()
    user.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)]
    user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
    kernel=ctypes.windll.kernel32
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wintypes.HANDLE,wintypes.DWORD,wintypes.LPWSTR,ctypes.POINTER(wintypes.DWORD)]
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle: return "private",None,None
    try:
        name=ctypes.create_unicode_buffer(32768); size=wintypes.DWORD(len(name))
        if not kernel.QueryFullProcessImageNameW(handle,0,name,ctypes.byref(size)): return "private",None,None
        if user.GetForegroundWindow()!=hwnd: return "private",None,None
        state,title=classify_window(buf.value,Path(name.value).name,exclusions)
        return state,title,{"hwnd":hwnd,"pid":pid.value,"process":Path(name.value).name} if state=="ok" else None
    finally: kernel.CloseHandle(handle)

def foreground_context(exclusions=()):
    state,title,_=foreground_details(exclusions)
    return state,title

def active_window(exclusions=()):
    return foreground_context(exclusions)[1]

def launch_app(name):
    if os.name!="nt": raise RuntimeError("Windows is required.")
    if name not in APPS: raise PermissionError("This application is not on the approved list.")
    # Absolute system paths prevent PATH-based executable substitution.
    path=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/APPS[name]
    if name=="File Explorer": path=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"explorer.exe"
    p=subprocess.Popen([str(path)],shell=False)
    return p.pid

def _powershell(script, **kwargs):
    if os.name!="nt": raise RuntimeError("Windows speech is required.")
    path=Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    return subprocess.run([str(path),"-NoProfile","-NonInteractive","-Command",script],
                          creationflags=subprocess.CREATE_NO_WINDOW,check=True,**kwargs)

def speak(text):
    script="Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Speak([Console]::In.ReadToEnd()); $s.Dispose()"
    _powershell(script,input=text[:2000],text=True,timeout=90,capture_output=True)

def listen():
    script="""Add-Type -AssemblyName System.Speech
$r=New-Object System.Speech.Recognition.SpeechRecognitionEngine
$r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$r.SetInputToDefaultAudioDevice()
$x=$r.Recognize([TimeSpan]::FromSeconds(8))
if ($x) { [Console]::Write($x.Text) }
$r.Dispose()
"""
    p=_powershell(script,capture_output=True,text=True,timeout=20)
    return p.stdout.strip()
