# JARVIS 0.1.72 audit and release notes

## Changes
- The existing per-run read concurrency and short cache remain in use. The benchmark in sidecar/bench/update-072.mjs compares serial and bounded concurrent/deduplicated fixture reads.
- Background agent mutations now write a hashed intent to an atomic local action journal before execution. Completed and uncertain actions cannot be repeated with identical arguments in the same agent folder. Failed or interrupted actions require review. Journal corruption stops the run.
- Local Windows OCR replaces unused image hash checks. It is separately opt-in, only used when accessibility exposes no text or controls, capped at one attempt per 15 seconds and skipped during high memory pressure or busy chat. Bounded text is classified locally into coarse error, blocked, complete, progress or unknown states. OCR text is not passed to the optional remote screen analyzer.
- Screen exclusions can be edited in the panel. Window titles and app names are checked before reading. Exclusions and secret filtering are best effort, and OCR can misread sensitive material.
- Risky shell commands now require confirmation even when ordinary prompts are skipped. Automatic self-email approval is disabled for risky connector actions.
- JARVIS_DATA_DIR takes precedence over the legacy environment variable. The latter and upstream binaries and model packages remain for compatibility. Removing the model SDK requires a separately tested provider migration.

## Limits
This is not general visual understanding. Windows OCR reads text, not objects or scene meaning. No video is retained by the OCR helper. Screen monitoring uses polling and is disabled by default. The screen budget does not yet check battery state. Existing agent restart recovery stops interrupted work for review, rather than resuming it automatically. Journal protection applies to background agent tools, not every foreground or connector path, and identical-argument detection cannot identify all equivalent actions. No automatic reconciliation or step-level verification is guaranteed. The action journal stores hashes and tool names, not arguments. Keep backups before updating.

## Tests
Run npm test in showcase/tauri/sidecar. Run node bench/update-072.mjs there for the synthetic latency benchmark. Windows CI builds and installs the unsigned package and checks bundled helpers. Interactive OCR accuracy, real upgrade from a user's existing installation, battery behavior and live provider latency require further Windows hardware tests.
