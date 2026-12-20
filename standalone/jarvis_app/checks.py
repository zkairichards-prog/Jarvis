"""Static verification of proposed Python files without executing project code."""
import ast
from pathlib import Path

def check_python(text,filename="draft.py"):
    if len(text)>64000: raise ValueError("Source exceeds check budget.")
    try:
        tree=ast.parse(text,filename=filename)
        compile(tree,filename,"exec")
        return {"ok":True,"check":"Python syntax and compilation","executed":False}
    except (SyntaxError,ValueError) as e:
        return {"ok":False,"check":"Python syntax and compilation","line":getattr(e,"lineno",None),
                "error":str(e)[:300],"executed":False}

def proposal_check(proposal):
    if Path(proposal["path"]).suffix.casefold()!=".py":
        return {"ok":None,"check":"No static checker for this file type","executed":False}
    return check_python(proposal["text"],proposal["path"])
