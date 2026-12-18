# JARVIS 0.1.75

Screen awareness is opt-in and quiet. Open Abilities → Routines. The Screen awareness
switch pauses sampling and clears the current context when turned off. Edit screen
privacy exclusions to exclude app or window title words. Screen context is held
in memory for questions. Local OCR and local scene recognition are separate opt-ins.
Routine changes never send screen alerts or spoken updates. Earlier automatic
screen-analysis preferences are disabled on load.

Local scene recognition checks Ollama's local /api/show capabilities before capture
and before each image request. A model must report vision capability and must not
be a remote model. For example, pull qwen3-vl:4b-instruct in Ollama, then enter that
exact tag when enabling Local scene recognition. Model availability and actual
inference depend on the local server and hardware. The app does not install models.

The Windows installer is distributed manually. Its updater has no signed feed
configured and reports this explicitly. To enable automatic updates, maintainers
must supply a trusted Tauri updater signing key (private key in CI secrets), its
matching public key in the app, signed updater artifacts and latest.json on the
official GitHub release, and an HTTPS endpoint in tauri.conf.json. Test signature
verification and failure recovery before enabling the feed. Authenticode signing
is separate and requires a legitimate Windows code-signing certificate. CI signs
only when configured; SIGNATURE.txt records the result.
