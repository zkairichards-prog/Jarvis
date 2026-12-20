"""Explicit local model selection using installed capabilities, without cloud fallback."""
from .model import Ollama,ModelError

def select_local(preferred,required=("completion",),allow_alternative=False,factory=Ollama):
    model=factory(preferred)
    caps=model.capabilities()
    if set(required).issubset(caps): return model,preferred
    if allow_alternative:
        for tag in model.models():
            if tag==preferred: continue
            try:
                candidate=factory(tag)
                if set(required).issubset(candidate.capabilities()): return candidate,tag
            except ModelError: continue
    raise ModelError("Selected local model lacks required capabilities: "+", ".join(required))
