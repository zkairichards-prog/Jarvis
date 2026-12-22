# JARVIS Architecture

JARVIS uses a Tauri desktop shell with a Node sidecar:

- `showcase/tauri/src-tauri`: native shell, tray, windows, hotkeys, voice and hands helpers
- `showcase/tauri/sidecar`: orchestration, conversations, storage, providers, tools, voice, memory and jobs
- `showcase/jarvis`: desktop overlay UI
- `showcase/panel`: settings and diagnostics UI
- `showcase/onboarding`: setup UI

Core boundaries are implemented as existing modules plus JARVIS-owned interfaces:
configuration/storage (`datadir.mjs`, `store.mjs`), local AI (`jarvis_local.mjs`,
`local.mjs`), providers, permissions (`safety.mjs`), tools, memory, voice,
screen/computer helpers, jobs and diagnostics.

Cloud integrations remain optional and isolated. Ollama discovery and streaming
use JARVIS-owned code and do not require external credentials.
