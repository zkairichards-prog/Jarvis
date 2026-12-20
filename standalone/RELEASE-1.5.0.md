# JARVIS 1.5.0

This release extends the 1.4.0 standalone runtime. Full behavioral parity and
equal model intelligence remain unverified.

| Area | Evidence |
|---|---|
| Planning | planning.py creates bounded scope-aware suggestions for tool runs |
| Work | actions.py and agent.py prepare new file proposals in a selected workspace; explicit UI approval required before creation, exclusive creation and readback verification |
| Audit | store.py persists progress events and action ledger, shown in task details |
| Legacy tests | Node pure-function legacy suite and Python regressions; see commands below |
| Intelligence | compare_tasks.py measures real local model text tasks when explicitly run; no live model benchmark was performed here |

Run from repository root

    node --test showcase/tauri/sidecar/test/{focus,problem-solving,safety,screen-policy,screen-semantics,skills,task-runtime}.test.mjs

Run from standalone

    python -m unittest discover -s tests -v
    python main.py --smoke
    node tests/legacy_baseline.mjs
    python parity_benchmark.py
    python compare_tasks.py --model qwen3:4b --run-local

The optional model runner benchmarks only standalone text generation. A
matched live legacy run with identical model weights, settings and tasks is
still required for an intelligence comparison. Browser and voice integration
require interactive Windows and microphone testing. Hosted CI tests are not
tests on the user's PC. Legacy integrations, general browser automation and
screen overlays remain incomplete. No user PC settings were changed.
