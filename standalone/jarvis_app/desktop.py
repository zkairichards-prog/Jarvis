"""Windows-only foreground metadata, explicit speech and push-to-talk."""
import ctypes
import os
import subprocess
from pathlib import Path

def active_window(exclusions=()):
    if os.name != "nt": return None
    user=ctypes.windll.user32
    user.GetForegroundWindow.restype=ctypes.c_void_p
    hwnd=user.GetForegroundWindow()
    if not hwnd: return None
    user.GetWindowTextLengthW.argtypes=[ctypes.c_void_p]
    user.GetWindowTextW.argtypes=[ctypes.c_void_p,ctypes.c_wchar_p,ctypes.c_int]
    n=min(user.GetWindowTextLengthW(hwnd),512)
    buf=ctypes.create_unicode_buffer(n+1)
    user.GetWindowTextW(hwnd,buf,n+1)
    title=buf.value
    private=("password","sign in","login","bank","payment","private","incognito","credential")
    if any(s.casefold() in title.casefold() for s in (*private,*exclusions) if s): return None
    return title or None

def speak(text):
    if os.name != "nt": raise RuntimeError("Windows speech is required")
    # Pass text via stdin, never interpolate it into a script.
    script="Add-Type -AssemblyName System.Speech; $s=New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Speak([Console]::In.ReadToEnd())"
    subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],
                   input=text,text=True,timeout=90,creationflags=subprocess.CREATE_NO_WINDOW,check=True)

def listen():
    if os.name != "nt": raise RuntimeError("Windows speech is required")
    script="""Add-Type -AssemblyName System.Speech
$r=New-Object System.Speech.Recognition.SpeechRecognitionEngine
$r.LoadGrammar((New-Object System.Speech.Recognition.DictationGrammar))
$r.SetInputToDefaultAudioDevice()
$x=$r.Recognize([TimeSpan]::FromSeconds(8))
if ($x) { [Console]::Write($x.Text) }
$r.Dispose()
"""
    p=subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",script],
                     capture_output=True,text=True,timeout=20,creationflags=subprocess.CREATE_NO_WINDOW,check=True)
    return p.stdout.strip()
