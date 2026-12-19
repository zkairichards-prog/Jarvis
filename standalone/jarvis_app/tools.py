"""Explicitly approved, bounded workspace operations."""
from pathlib import Path
from .policy import allowed_file

def read_text(root, relative):
    p=allowed_file(root,relative)
    if not p.is_file() or p.stat().st_size>100000: raise ValueError("Choose a text file under 100 KB")
    return p.read_text(encoding="utf-8")

def write_new(root, relative, text, approved=False):
    if not approved: raise PermissionError("Writing requires approval")
    p=allowed_file(root,relative)
    if len(text)>100000: raise ValueError("Draft too large")
    # Exclusive creation avoids overwriting existing user files.
    with p.open("x",encoding="utf-8") as f: f.write(text)
    if p.read_text(encoding="utf-8")!=text: raise OSError("Verification failed")
    return str(p)
