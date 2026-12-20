"""Static Python navigation for a selected workspace. Never imports project code."""
import ast
from .workspace import MAX_BYTES

DEFS=(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)

def navigate(workspace, symbol, references=False):
    if not isinstance(symbol,str) or not symbol.isidentifier() or len(symbol)>100:
        raise ValueError("Use a Python identifier.")
    results=[]
    for path in workspace.list():
        if not path.casefold().endswith(".py"): continue
        try:
            # Read through the workspace redaction boundary. Source may be truncated.
            source=workspace.read(path)
            tree=ast.parse(source)
        except (OSError,ValueError,PermissionError,UnicodeError,SyntaxError):
            continue
        lines=source.splitlines()
        nodes=sorted(ast.walk(tree),key=lambda n:(getattr(n,"lineno",0),getattr(n,"col_offset",0)))
        for node in nodes:
            if references:
                match=(isinstance(node,ast.Name) and node.id==symbol or
                       isinstance(node,ast.Attribute) and node.attr==symbol)
            else:
                match=isinstance(node,DEFS) and node.name==symbol
            if not match: continue
            line=node.lineno
            results.append({"path":path,"line":line,"end_line":getattr(node,"end_lineno",line),
                            "text":lines[line-1][:220],"kind":type(node).__name__})
            if len(results)>=16: return results
    return results
