# JARVIS

JARVIS is a local-first desktop AI assistant built with Tauri and a Node sidecar.

## Features

- Ollama model discovery, switching, streaming and cancellation
- Conversation history and persistent memory
- Voice, screen awareness, computer tools and background tasks
- Platform permissions and diagnostics
- Tauri desktop shell for Windows, macOS and Linux
- Migration from legacy Roamies configuration and data

## Requirements

- Node.js 22+
- Ollama for the recommended local setup
- Windows 11 for the primary installer target

## Development

```sh
cd showcase/tauri/sidecar
npm ci
npm test

cd ..
./build.sh dev
```

The Ollama default is `http://127.0.0.1:11434`. Override it with `OLLAMA_HOST`
or `JARVIS_OLLAMA_HOST`.

Cloud providers are optional. Core local operation does not require API keys.

## Data locations

- Windows: `%APPDATA%\JARVIS\Data`
- macOS: `~/Library/Application Support/JARVIS/Data`
- Linux: `~/.local/share/JARVIS/Data`

Legacy `~/Roamies/Data`, `~/.gg/sidekick`, and `~/.gg/sidekick.json` data is
copied and verified into JARVIS-owned storage. Legacy files are retained.

## License and attribution

JARVIS retains AGPL-3.0 inheritance from the original Roamies codebase. Third-party
copyright and license notices are in `THIRD_PARTY_NOTICES.md`.
