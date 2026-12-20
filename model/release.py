"""Promote or roll back the Ollama model alias used by JARVIS's desktop model picker."""
import argparse
import json
import re

from evaluate import api, endpoint, evaluate

STABLE = "jarvis-stable:latest"
PREVIOUS = "jarvis-previous:latest"


def models(host):
    return {m["name"]: m["digest"] for m in api(f"{host}/api/tags", timeout=10)["models"]}


def copy(host, source, destination):
    api(f"{host}/api/copy", {"source": source, "destination": destination}, timeout=30)


def promote(host, candidate):
    if not re.fullmatch(r"jarvis-candidate:[a-zA-Z0-9_.-]+", candidate):
        raise ValueError("use a versioned candidate such as jarvis-candidate:v1")
    before = models(host)
    digest = before.get(candidate)
    if not digest:
        raise ValueError("candidate is missing from Ollama")
    report = evaluate(f"{host}/v1", candidate)
    print(json.dumps(report, indent=2))
    if not report["passed"]:
        return 1
    current = models(host)
    if current.get(candidate) != digest or current.get(STABLE) != before.get(STABLE):
        raise ValueError("candidate or stable model changed during evaluation")
    if STABLE in current and current[STABLE] != digest:
        copy(host, STABLE, PREVIOUS)
        if models(host).get(PREVIOUS) != current[STABLE]:
            raise ValueError("previous stable model could not be verified")
    if current.get(STABLE) != digest:
        copy(host, candidate, STABLE)
    if models(host).get(STABLE) != digest:
        raise ValueError("stable model digest could not be verified")
    print(f"Promoted {candidate} to {STABLE} ({digest}).")
    return 0


def rollback(host):
    digest = models(host).get(PREVIOUS)
    if not digest:
        raise ValueError("there is no previous stable model")
    copy(host, PREVIOUS, STABLE)
    if models(host).get(STABLE) != digest:
        raise ValueError("roll back digest could not be verified")
    print(f"Restored {STABLE} ({digest}).")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="http://127.0.0.1:11434")
    parser.add_argument("--approve", action="store_true", required=True, help="Confirm the requested alias change")
    parser.add_argument("operation", choices=("promote", "rollback"))
    parser.add_argument("candidate", nargs="?")
    args = parser.parse_args()
    try:
        host, loopback = endpoint(args.host)
        if not loopback:
            raise ValueError("alias changes are limited to a local Ollama server")
        if (args.operation == "promote") != bool(args.candidate):
            raise ValueError("supply a candidate name for promotion only")
        raise SystemExit(promote(host, args.candidate) if args.candidate else rollback(host))
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(2, f"Release operation failed: {exc}\n")
