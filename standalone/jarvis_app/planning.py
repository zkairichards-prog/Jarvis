"""Deterministic reviewable plans for multi-file tasks. Steps never authorize writes."""
from dataclasses import dataclass
import re

@dataclass(frozen=True)
class Plan:
    objective: str
    steps: tuple
    def prompt(self):
        return "Suggested plan (adjust to evidence):\n"+"\n".join(f"{i+1}. {s}" for i,s in enumerate(self.steps))

def plan(goal,workspace=False,web=False):
    goal=goal.strip()
    if not goal: raise ValueError("An objective is required.")
    steps=[]
    if workspace:
        steps.append("List the selected workspace and locate relevant files.")
        steps.append("Read the relevant files and check evidence.")
    if web: steps.append("Search the permitted public source if needed and read relevant results.")
    if re.search(r"\b(create|write|draft|save|export)\b",goal,re.I) and workspace:
        steps.append("Prepare a new-file proposal for explicit user review.")
    steps.append("Summarize verified findings and identify unresolved work.")
    return Plan(goal[:4000],tuple(steps))
