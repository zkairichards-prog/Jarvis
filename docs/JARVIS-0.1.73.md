# JARVIS 0.1.73
## Implemented
- Windows local OCR now returns bounded text and normalized line locations. The local layout interpreter identifies status cues and their screen region. Accessibility remains first. No images are saved or sent by this path. OCR is opt-in and privacy exclusions still apply.
- Interrupted agents and ambiguous scheduled dispatches are paused for review. Pause/resume controls terminate the worker and start a new bounded run only after confirmation, retaining the action journal. Cancellation uses the existing stop control. This is a reviewed restart, not a suspended process or automatic replay.
- Windows power status is read without changing settings. Scheduled work waits for AC power; unknown power status also holds scheduled work. Optional OCR slows on battery and stops at low or unknown battery percentage.
- Agent orchestration no longer directly imports the upstream model core for point scaling or metadata registration. The model adapter still uses the upstream SDK. Other modules and build tools still depend on it. Full removal requires provider/auth/tool compatibility work.

## Verification
Run npm test and npm run build in showcase/tauri/sidecar. Run node bench/release-073.mjs for a local component benchmark using real temporary files and 40 iterations. This is not a Windows, GPU, OCR accuracy, or end-to-end model benchmark. Windows CI builds and tests the installer. Interactive OCR and upgrade on the user's PC remain unverified. The installer is unsigned unless a real signing identity is provided.
