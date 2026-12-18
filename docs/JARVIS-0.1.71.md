# JARVIS 0.1.71

## What changed

- Background tool calls now have a per-task action budget. Read-only calls can run concurrently up to three at a time, share in-flight requests and reuse results briefly. Other calls wait for preceding work and invalidate cached reads.
- Task plans persist checkpoint information. Interrupted work is marked for review on restart. Side effects are never automatically replayed.
- Screen monitoring is opt-in. An additional opt-in samples a local foreground window image at most once every 15 seconds when resources allow. It compares hashes, deletes the temporary image, and does not upload it. Text analysis remains separately controlled.
- JARVIS copies legacy Roamies data to the JARVIS directory after verifying file hashes. The original remains available for recovery. Migration falls back to the old directory if verification fails.
- The app no longer uses the upstream update feed. Install releases manually until a JARVIS signing key and update feed are configured.

## Limits and permissions

Screen sampling detects changes, not the meaning of pixels. Accessible text and window metadata provide the existing screen context. Sensitive-window exclusions are best effort. Pause monitoring whenever private material may appear. The app does not continuously record video.

Existing tool permissions and confirmation gates still apply. The action budget limits a run, and the task runner should report when it needs help. Recovery requires reviewing interrupted actions before retrying. This update does not train the model or remove all upstream dependencies. Some internal names and dependencies remain for compatibility.

## Verification

Run npm tests in showcase/tauri/sidecar and the frontend build in showcase/tauri. Windows-specific behavior requires a Windows machine. Keep the old installer and legacy data directory for rollback.
