# JARVIS 1.4.0 parity assessment

Reference: legacy 0.1.75 source in showcase/tauri/sidecar, Windows hands
in showcase/tauri/src-tauri/hands-win, standalone 1.3.0 at
8158412e30b73f8405ac120c1924ccc51a9bcf51. Legacy project AGPL-3.0;
LICENSE and build notices retained. New code is independent Python and
Windows UI Automation. No legacy executable or service is invoked.

| Capability | Status | Evidence and limits |
|---|---|---|
| Conversation/context | Partial | engine.py, store.py persist recent turns and relevant approved facts; model quality unmeasured |
| Local/hosted models | Partial | model.py, providers.py; local capabilities checked, hosted text opt-in; no live hosted test |
| Voice | Partial | voice.py local Windows speech, optional wake and stop; live microphone recognition unverified |
| Screen | Partial | screen.py, visual.py quiet opt-in labels and explicit local image; no general continuous scene recognition |
| Browser | Partial | browser.py UIA tab, field, click, read; Windows fixture tests protocol, actual browser interactive verification needed |
| Desktop | Partial | control.py foreground UIA on supported apps; no arbitrary coordinate control |
| Web | Partial | knowledge.py opt-in public Wikipedia search/read; general web search unavailable |
| Files | Partial | workspace.py scoped read/search, approved new file export; no arbitrary modifications |
| Skills | Partial | skills.py, store.py user-authored workflows retrieved as untrusted instructions; no automatic learning |
| Jobs | Partial | store.py, engine.py durable drafts, cancellation, paused recovery, schedules and dependencies; resumes a fresh answer |
| Reminders/focus | Partial | focus.py, store.py timed focus and one-shot reminders; no calendar integration |
| Guidance | Partial | guidance.py step viewer; no overlay pointing |
| Completion watch | Partial | browser.py bounded read-only ChatGPT signals; live signed-in behavior unverified |
| Integrations | Partial | Ollama, optional OpenAI, Wikipedia, Windows; legacy connectors not ported |
| Independence | Partial | Python/Tk, SQLite and Windows APIs; hosted Windows packaging verifies no legacy process, not an independently provisioned clean VM |
| Safety | Partial | scoped read tools and explicit UI confirmations; model output never grants authority |

Full parity is not established. Legacy integrations, general browser agent,
advanced pointing, automatic skill learning, native OCR, broad desktop
control, richer schedules and model/provider integrations remain gaps.
No tests on the user's PC or live legacy model were performed. The strongest
usable local model depends on available Ollama models and memory; select a
tool/vision-capable model verified by the local server.

Tests: python -m unittest discover -s tests -v; python main.py --smoke.
Windows CI additionally runs windows_uia_smoke.py, windows_controls_smoke.py,
desktop fixture smoke, NSIS install, launch, shortcuts and uninstall.
No microphone or live signed-in browser test is represented as a passing
interactive test. Installer is unsigned unless a genuine certificate is used.

License: project AGPL-3.0, independent dependencies retain their own licenses.
Legacy behavior was referenced; no legacy runtime is bundled.
