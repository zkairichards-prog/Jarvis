"""User-authored local workflow instructions. Skills never grant tool permissions."""
import re
import uuid

def validate(name,description,steps):
    if not name.strip() or len(name)>60 or not description.strip() or len(description)>200:
        raise ValueError("Use a short skill name and description.")
    if not steps.strip() or len(steps)>6000: raise ValueError("Use 1–6000 characters of instructions.")
    if re.search(r"(?i)(?:sk-[a-z0-9]{20,}|-----BEGIN .*PRIVATE KEY-----|password\s*[:=]\s*\S+)",steps):
        raise ValueError("Remove credentials from the skill.")
    return name.strip(),description.strip(),steps.strip()

def relevant(rows,query,limit=3):
    words=set(re.findall(r"\w+",query.casefold()))
    ranked=[]
    for row in rows:
        tokens=set(re.findall(r"\w+",(row["name"]+" "+row["description"]).casefold()))
        score=len(words & tokens)
        if score: ranked.append((score,row))
    return [r for _,r in sorted(ranked,key=lambda x:-x[0])[:limit]]
