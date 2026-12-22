# Roamies to JARVIS Migration

## Migrated

- Application identity: product name, identifiers, executable/helper names and user-facing strings
- Web asset namespace: `showcase/roamies` became `showcase/jarvis`
- Native helper names: `jarvis-node`, `jarvis-voice`, `jarvis-hands`, `jarvis-overlay`
- Configuration migration: legacy `~/Roamies/Data`, `~/.gg/sidekick`, and `sidekick.json`
- Local data ownership: JARVIS now uses platform user-data directories
- Ollama: JARVIS-owned model discovery and streaming in `jarvis_local.mjs`

Migration is copy-first and versioned, with backup files and atomic writes.
Legacy files remain on disk.

## Retained compatibility

- `ROAMIES_DATA_DIR` and `ROAMIES_AGENT` remain accepted only as migration/test overrides
- Legacy files in `~/Roamies/Data` and `~/.gg/sidekick` are read only for migration
- Historical upstream references and third-party notices remain in license documentation

No runtime call to a Roamies account, service, executable or endpoint is required.
