"""Reviewable file creation. No action is authorized by model output."""
import hashlib
import json
from pathlib import Path
from .workspace import hidden_or_sensitive,is_link,EXTENSIONS
from .tools import write_new

class DraftActions:
    def __init__(self,workspace):
        self.workspace=workspace
        self.proposals={}

    def propose(self,path,text):
        if not isinstance(path,str) or not isinstance(text,str) or len(text)>12000:
            raise ValueError("Use a short text draft.")
        p=Path(path.replace("\\","/"))
        if len(p.parts)!=1 or p.is_absolute() or p.suffix.casefold() not in EXTENSIONS or hidden_or_sensitive(p.name) or ":" in path:
            raise PermissionError("Use a new supported text filename in the selected folder.")
        root=self.workspace.root
        if is_link(root) or (root/p).exists(): raise PermissionError("Existing or redirected files cannot be replaced.")
        payload={"path":p.name,"text":text}
        key=hashlib.sha256(json.dumps([str(root),payload],sort_keys=True).encode()).hexdigest()
        if len(self.proposals)>=3 and key not in self.proposals: raise ValueError("Draft limit reached.")
        self.proposals[key]=payload
        return {"proposal":key,"status":"awaiting user review","path":p.name}

    def apply(self,key,approved=False):
        if not approved: raise PermissionError("Explicit approval required.")
        p=self.proposals[key]
        root=self.workspace.root
        if is_link(root): raise PermissionError("Workspace changed.")
        return write_new(root,p["path"],p["text"],approved=True)

    def propose_edit(self,path,old,new):
        if not all(isinstance(x,str) for x in (path,old,new)) or not old or len(old)>12000 or len(new)>12000:
            raise ValueError("Provide a bounded exact replacement.")
        source=self.workspace.path(path)
        raw=source.read_bytes()
        if len(raw)>64000: raise ValueError("File exceeds edit budget.")
        text=raw.decode("utf-8")
        if text.count(old)!=1: raise ValueError("The original text must occur exactly once.")
        updated=text.replace(old,new,1)
        if updated==text: raise ValueError("The proposed edit changes nothing.")
        if len(updated.encode())>64000: raise ValueError("Edited file exceeds budget.")
        if source.suffix.casefold()==".py":
            import ast
            ast.parse(updated,filename=source.name)
        digest=hashlib.sha256(raw).hexdigest()
        payload={"path":path,"text":updated,"original":text,"digest":digest,"kind":"edit"}
        key=hashlib.sha256(json.dumps([str(self.workspace.root),payload],sort_keys=True).encode()).hexdigest()
        if len(self.proposals)>=3 and key not in self.proposals: raise ValueError("Proposal limit reached.")
        self.proposals[key]=payload
        return {"proposal":key,"status":"awaiting user review","path":path}

    def diff(self,key):
        import difflib
        p=self.proposals[key]
        return "".join(difflib.unified_diff(p.get("original","").splitlines(keepends=True),
            p["text"].splitlines(keepends=True),fromfile=p["path"],tofile=p["path"]+" (proposed)"))

    def apply_edit(self,key,approved=False):
        import os
        import tempfile
        if not approved: raise PermissionError("Explicit approval required.")
        p=self.proposals[key]
        if p.get("kind")!="edit": raise ValueError("Not an edit.")
        target=self.workspace.path(p["path"])
        original=target.read_bytes()
        if hashlib.sha256(original).hexdigest()!=p["digest"]:
            raise PermissionError("File changed since review. Generate a new proposal.")
        # Keep a local recovery copy outside the project. Never execute project code.
        backup_dir=self.workspace_backup_root()
        backup_dir.mkdir(parents=True,exist_ok=True)
        backup=backup_dir/(key+".bak")
        try:
            with backup.open("xb") as f: f.write(original)
        except FileExistsError:
            if backup.read_bytes()!=original: raise PermissionError("Backup collision.")
        fd,tmp=tempfile.mkstemp(prefix=".jarvis-",dir=target.parent)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(p["text"].encode("utf-8")); f.flush(); os.fsync(f.fileno())
            # Recheck immediately before replacement; retain backup on any failure.
            target=self.workspace.path(p["path"])
            if hashlib.sha256(target.read_bytes()).hexdigest()!=p["digest"]:
                raise PermissionError("File changed during review.")
            os.replace(tmp,target)
            if target.read_bytes()!=p["text"].encode("utf-8"): raise OSError("Verification failed; backup retained.")
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        return str(target),str(backup)

    def rollback(self,key,approved=False):
        import os
        import tempfile
        if not approved: raise PermissionError("Explicit rollback approval required.")
        p=self.proposals[key]
        if p.get("kind")!="edit": raise ValueError("Not an edit.")
        target=self.workspace.path(p["path"])
        if target.read_bytes()!=p["text"].encode("utf-8"):
            raise PermissionError("File changed after editing; rollback stopped.")
        backup=self.workspace_backup_root()/(key+".bak")
        original=backup.read_bytes()
        if hashlib.sha256(original).hexdigest()!=p["digest"]: raise PermissionError("Invalid backup.")
        fd,tmp=tempfile.mkstemp(prefix=".jarvis-",dir=target.parent)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(original); f.flush(); os.fsync(f.fileno())
            if target.read_bytes()!=p["text"].encode("utf-8"): raise PermissionError("File changed during rollback.")
            os.replace(tmp,target)
            if target.read_bytes()!=original: raise OSError("Rollback verification failed.")
        finally:
            if os.path.exists(tmp): os.unlink(tmp)
        return str(target)

    def preview_overlay(self):
        """Return reviewed edit candidates for a combined test run. No writes."""
        overlay={}
        for p in self.proposals.values():
            if p.get("kind")!="edit": continue
            if p["path"] in overlay: raise ValueError("Conflicting proposals for the same file.")
            target=self.workspace.path(p["path"])
            if hashlib.sha256(target.read_bytes()).hexdigest()!=p["digest"]:
                raise PermissionError("A proposed file changed. Refresh the proposal.")
            overlay[p["path"]]=p["text"]
        return overlay

    def workspace_backup_root(self):
        from .lifecycle import data_root
        return data_root()/"edit-backups"
