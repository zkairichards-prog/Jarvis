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
