"""Interruptible Windows speech. No microphone access until explicitly requested."""
import os
import subprocess
import threading
from pathlib import Path

class Speech:
    def __init__(self):
        self.lock=threading.Lock()
        self.process=None
        self.generation=0

    def stop(self):
        with self.lock:
            self.generation+=1
            p=self.process
            self.process=None
        if p and p.poll() is None:
            p.terminate()

    def speak(self,text):
        if os.name!="nt": raise RuntimeError("Windows speech is unavailable.")
        script="""Add-Type -AssemblyName System.Speech
$s=New-Object System.Speech.Synthesis.SpeechSynthesizer
try { $s.Speak([Console]::In.ReadToEnd()) } finally { $s.Dispose() }
"""
        path=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        with self.lock:
            generation=self.generation
            p=subprocess.Popen([str(path),"-NoProfile","-NonInteractive","-Command",script],
                stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                text=True,creationflags=subprocess.CREATE_NO_WINDOW)
            self.process=p
        try:
            p.communicate(text[:2000],timeout=90)
            if p.returncode and generation==self.generation: raise RuntimeError("Speech failed.")
        finally:
            if p.poll() is None: p.kill()
            with self.lock:
                if self.process is p: self.process=None

class WakeListener:
    """Optional local constrained grammar. Stops by terminating its own process."""
    def __init__(self,emit):
        self.emit=emit; self.process=None; self.generation=0

    def start(self):
        if os.name!="nt" or self.process: return False
        script="""Add-Type -AssemblyName System.Speech
$r=New-Object System.Speech.Recognition.SpeechRecognitionEngine
try {
  $g=New-Object System.Speech.Recognition.GrammarBuilder
  $g.Append('Hey Jarvis')
  $r.LoadGrammar((New-Object System.Speech.Recognition.Grammar($g)))
  $r.SetInputToDefaultAudioDevice()
  while ($true) {
    $x=$r.Recognize([TimeSpan]::FromSeconds(3))
    if ($x -and $x.Confidence -ge 0.8) { [Console]::WriteLine('wake'); [Console]::Out.Flush() }
  }
} finally { $r.Dispose() }
"""
        path=Path(os.environ["SystemRoot"])/"System32/WindowsPowerShell/v1.0/powershell.exe"
        p=subprocess.Popen([str(path),"-NoProfile","-NonInteractive","-Command",script],
          stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
        self.process=p; self.generation+=1; generation=self.generation
        def read():
            try:
                for line in p.stdout:
                    if generation!=self.generation: break
                    if line.strip()=="wake": self.emit(("wake",generation))
            finally:
                p.stdout.close()
                if generation==self.generation: self.emit(("wake_closed",generation))
        threading.Thread(target=read,daemon=True).start()
        return True

    def stop(self):
        self.generation+=1
        p=self.process; self.process=None
        if p and p.poll() is None: p.terminate()
