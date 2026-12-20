"""Bounded retrieval of source excerpts with line numbers for coding tasks."""
import re

def excerpts(workspace,query,limit=8):
    if not isinstance(query,str) or not query.strip() or len(query)>200:
        raise ValueError("Use a short search query.")
    terms=set(re.findall(r"[a-zA-Z_][a-zA-Z_0-9]{2,}",query.casefold()))
    if not terms: return []
    hits=[]
    for path in workspace.list():
        try: lines=workspace.read(path).splitlines()
        except (OSError,ValueError,PermissionError,UnicodeError): continue
        for i,line in enumerate(lines):
            tokens=set(re.findall(r"[a-zA-Z_][a-zA-Z_0-9]{2,}",line.casefold()))
            score=len(terms & tokens)+2*len(terms & set(re.findall(r"[a-zA-Z_][a-zA-Z_0-9]{2,}",path.casefold())))
            if score:
                hits.append((score,path,i+1))
    hits.sort(key=lambda x:(-x[0],x[1],x[2]))
    used=set(); out=[]
    for score,path,line in hits:
        if any(p==path and abs(n-line)<5 for p,n in used): continue
        try: lines=workspace.read(path).splitlines()
        except (OSError,ValueError,PermissionError,UnicodeError): continue
        start=max(0,line-3); end=min(len(lines),line+2)
        out.append({"path":path,"line":start+1,"text":"\n".join(lines[start:end])[:900]})
        used.add((path,line))
        if len(out)>=min(12,max(1,limit)): break
    return out
