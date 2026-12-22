# Dependency Audit

| Dependency | Use | Disposition |
|---|---|---|
| `@kenkaiiii/gg-agent`, `gg-core`, `gg-ai`, `ggcoder` | Existing sidecar orchestration, provider/model and tool support | Retained for compatibility; JARVIS-owned local Ollama interface added |
| Anthropic Claude Agent SDK | Optional Claude integration | Isolated optional provider |
| Zod | Tool/result schemas | Preserved general-purpose dependency |
| Tauri/Tauri plugins | Desktop shell, tray, updater | Preserved |
| Ollama | Local model runtime | JARVIS-owned discovery and streaming |
| VoiceStudio/Fish/Gemini | Optional voice providers | Isolated optional integrations |
| Roamies package, application, account and paths | Original implementation branding and migration source | Replaced or migration-only |

Retained upstream dependencies do not require the original Roamies desktop application
or account.
