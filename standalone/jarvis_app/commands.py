"""Explicit, deterministic local controls. No model-supplied shell execution."""
from .desktop import APPS
from .policy import allowed_file
from pathlib import Path
from itertools import islice

def parse_command(text):
    stripped=text.strip()
    if stripped.casefold() in {"pc status","system status","computer status"}: return ("status",None)
    for name in APPS:
        if stripped.casefold() in {f"open {name}".casefold(),f"launch {name}".casefold()}:
            return ("open_app",name)
    if stripped.casefold().startswith("remember:"):
        return ("remember",stripped[9:].strip())
    return None

def list_workspace(root):
    root=Path(root).resolve()
    if not root.is_dir(): raise ValueError("Select an existing folder.")
    results=[]
    for p in sorted(islice(root.iterdir(), 500),key=lambda p:p.name.casefold()):
        if p.is_symlink(): continue
        try: allowed_file(root,p.name)
        except PermissionError: continue
        results.append(("Folder" if p.is_dir() else "File",p.name))
        if len(results)>=100: break
    return results
