"""Run a fixed Python unittest command in a temporary copy after explicit approval.

This is process isolation, not a security sandbox. Tests execute project code
with the user's OS permissions. Never run tests from an untrusted project.
"""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from .workspace import is_link,hidden_or_sensitive,EXTENSIONS

MAX_FILES=300
MAX_BYTES=8_000_000

def snapshot(root,destination):
    root=Path(root).resolve()
    dest=Path(destination)
    count=total=0
    for base,dirs,files in os.walk(root,followlinks=False):
        base=Path(base)
        dirs[:]=[d for d in dirs if not hidden_or_sensitive(d) and not is_link(base/d)
                  and d.casefold() not in {"__pycache__","build","dist","target"}]
        for name in files:
            p=base/name
            if hidden_or_sensitive(name) or is_link(p) or p.suffix.casefold() not in EXTENSIONS: continue
            size=p.stat().st_size
            if size>64000: continue
            count+=1; total+=size
            if count>MAX_FILES or total>MAX_BYTES: raise ValueError("Project exceeds verification budget.")
            out=dest/p.relative_to(root); out.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(p,out)
    return count

def run_tests(root,approved=False,cancel=None,timeout=60,overlay=None):
    if not approved: raise PermissionError("Running project code requires explicit approval.")
    cancel=cancel or threading.Event()
    if cancel.is_set(): raise InterruptedError("Cancelled.")
    with tempfile.TemporaryDirectory(prefix="jarvis-check-") as d:
        count=snapshot(root,d)
        if overlay:
            from .workspace import Workspace
            ws=Workspace(root)
            for relative,text in overlay.items():
                source=ws.path(relative)
                target=Path(d)/source.relative_to(ws.root)
                if not target.exists(): raise PermissionError("File not in snapshot.")
                target.write_text(text,encoding="utf-8")
        # Frozen Python is JARVIS.exe, not an interpreter. Require an explicitly
        # installed Python executable and never invoke a shell or project script.
        if getattr(sys,"frozen",False):
            exe=shutil.which("python")
            if not exe: raise RuntimeError("Python is required for project test verification.")
        else: exe=sys.executable
        env={k:v for k,v in os.environ.items() if k.upper() in {"SYSTEMROOT","WINDIR","PATH","TEMP","TMP","HOME","USERPROFILE"}}
        env["PYTHONDONTWRITEBYTECODE"]="1"
        with tempfile.TemporaryFile() as output:
            # Explicitly add only the temporary project root after isolated startup.
            bootstrap="import sys,unittest; sys.path.insert(0,sys.argv[1]); suite=unittest.defaultTestLoader.discover('tests'); result=unittest.TextTestRunner().run(suite); sys.exit(0 if result.wasSuccessful() and result.testsRun else 1)"
            proc=subprocess.Popen([exe,"-I","-c",bootstrap,d],
                cwd=d,env=env,stdout=output,stderr=subprocess.STDOUT,shell=False,
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            start=time.monotonic(); stopped=None
            try:
                while proc.poll() is None:
                    if cancel.is_set() or time.monotonic()-start>min(120,max(1,timeout)):
                        stopped="cancelled" if cancel.is_set() else "timeout"
                        proc.kill(); break
                    time.sleep(.05)
                proc.wait(timeout=5)
            finally:
                if proc.poll() is None: proc.kill(); proc.wait(timeout=5)
            output.seek(0); data=output.read(16000).decode("utf-8",errors="replace")
        return {"exit_code":proc.returncode,"stopped":stopped,"output":data,"files":count,
                "verified":proc.returncode==0 and not stopped}
