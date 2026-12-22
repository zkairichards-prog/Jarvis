# Test Report

Run on 2026-12-22 in the Linux development environment.

- `npm ci --ignore-scripts`: passed
- `npm test` in `showcase/tauri/sidecar`: passed
- JARVIS Ollama discovery/streaming test: passed
- Data migration tests: passed
- Linux sidecar, Tauri shell and voice helper debug build: passed
- Rust shell: blocked in this Linux environment by missing packaged external binaries
  `binaries/jarvis-voice-*` and build-time native helper outputs
- Windows build/install verification: not available in this Linux environment
- macOS build verification: not available
- `npm audit --omit=dev --audit-level=high`: 1 critical and 3 moderate/high findings in transitive dependencies
