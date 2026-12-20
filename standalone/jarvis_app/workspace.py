"""Task-scoped inspection of a user-selected, local text workspace."""
from pathlib import Path
from itertools import islice
import os
import stat

EXTENSIONS={".txt",".md",".csv",".json",".log",".py",".js",".ts",".html",".css",".xml",".yaml",".yml"}
DENIED={"appdata","windows","system32","program files","program files (x86)","credentials",".ssh",".git",".aws",".config","node_modules","venv","secrets"}
SECRET=("password","credential","secret","token","api_key","apikey","private_key",".env","id_rsa")
MAX_FILES=80
MAX_BYTES=64000

def hidden_or_sensitive(name):
    s=name.casefold()
    if s.split(".")[0].rstrip(" ") in {"con","prn","aux","nul",*(f"com{i}" for i in range(1,10)),*(f"lpt{i}" for i in range(1,10))}: return True
    return s.startswith(".") or s in DENIED or any(word in s for word in SECRET)

def is_link(path):
    try:
        info=path.lstat()
        return path.is_symlink() or bool(getattr(info,"st_file_attributes",0)&getattr(stat,"FILE_ATTRIBUTE_REPARSE_POINT",1024))
    except OSError: return True

class Workspace:
    def __init__(self,root):
        raw=Path(root).absolute()
        if any(is_link(p) for p in (raw,*raw.parents)): raise PermissionError("Linked or redirected workspace is not supported.")
        self.root=raw.resolve(strict=True)
        if not self.root.is_dir() or self.root==Path(self.root.anchor) or Path.home().resolve().is_relative_to(self.root):
            raise PermissionError("Choose a dedicated project folder, not a drive or home folder.")
        if any(hidden_or_sensitive(p) for p in self.root.parts[1:]):
            raise PermissionError("Choose a non-sensitive project folder.")
        if os.name=="nt" and str(self.root).startswith("\\\\"):
            raise PermissionError("Network folders are not supported.")

    def path(self,relative):
        if not isinstance(relative,str) or len(relative)>260: raise ValueError("Invalid file path.")
        rel=Path(relative.replace("\\","/"))
        if rel.is_absolute() or rel.drive or any(p in ("..",".") or hidden_or_sensitive(p) or ":" in p for p in rel.parts):
            raise PermissionError("Outside workspace or sensitive path.")
        current=self.root
        for part in rel.parts:
            current=current/part
            if is_link(current): raise PermissionError("Linked or unavailable path.")
        p=current.resolve(strict=True)
        if not p.is_relative_to(self.root) or p.suffix.casefold() not in EXTENSIONS or not p.is_file():
            raise PermissionError("Only supported text files within the workspace can be read.")
        return p

    def list(self):
        files=[]; folders=[(self.root,0)]; examined=0
        while folders and len(files)<MAX_FILES and examined<800:
            folder,depth=folders.pop(0)
            for p in islice(folder.iterdir(),min(200,800-examined)):
                examined+=1
                if hidden_or_sensitive(p.name) or is_link(p): continue
                if p.is_dir() and depth<3: folders.append((p,depth+1))
                elif p.is_file() and p.suffix.casefold() in EXTENSIONS and p.stat().st_size<=MAX_BYTES:
                    files.append(p.relative_to(self.root).as_posix())
                if len(files)>=MAX_FILES: break
        return sorted(files)

    def read(self,relative):
        p=self.path(relative)
        with p.open("rb") as f: data=f.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES: raise ValueError("File exceeds read budget.")
        text=data.decode("utf-8-sig")
        # Avoid passing obvious key/token assignments to the model.
        lines=["[redacted]" if any(s in line.casefold() for s in SECRET) else line for line in text.splitlines()]
        return "\n".join(lines)[:12000]

    def read_lines(self,relative,start=1,count=60):
        """Read a bounded page with original line numbers and credential redaction."""
        if type(start) is not int or type(count) is not int or start<1 or count<1 or count>120:
            raise ValueError("Use a positive line number and at most 120 lines.")
        p=self.path(relative)
        with p.open("rb") as f: data=f.read(MAX_BYTES+1)
        if len(data)>MAX_BYTES: raise ValueError("File exceeds read budget.")
        lines=data.decode("utf-8-sig").splitlines()
        result=[]
        for number,line in enumerate(lines[start-1:start-1+count],start):
            safe="[redacted]" if any(s in line.casefold() for s in SECRET) else line
            result.append({"line":number,"text":safe[:240]})
        return {"path":relative,"lines":result,"total_lines":len(lines),
                "next_line":start+count if start+count<=len(lines) else None}

    def search(self,query):
        if not isinstance(query,str) or not query.strip() or len(query)>100: raise ValueError("Use a short literal search term.")
        matches=[]
        for name in self.list()[:30]:
            try:
                for i,line in enumerate(self.read(name).splitlines(),1):
                    if query.casefold() in line.casefold():
                        matches.append({"path":name,"line":i,"text":line[:160]})
                    if len(matches)>=12: return matches
            except (OSError,ValueError,PermissionError,UnicodeError): continue
        return matches
