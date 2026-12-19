# JARVIS Standalone 1.3.0 — Desktop Parity Preview

Windows x64 desktop assistant. Independent native Python/Tk, SQLite,
Windows speech, Windows UI Automation and loopback Ollama. No legacy
Roamies sidecar, data directory, Node installation or agent SDK is needed.
The old implementation remains separately available and licensed.

## Use

1. Quit an existing JARVIS via Settings or its tray menu, then run the installer.
   Optionally enable startup with Windows. Settings and local data are retained.
2. Open JARVIS. In Settings, select the local Ollama text model. The default
   is qwen3:4b. Ollama must be installed and running. No API key is needed.
   Ctrl+Alt+J opens JARVIS; Ctrl+Alt+X pauses a job if registered successfully.
3. **Command**: type a question or use Talk, review dictation and send.
   Normal replies stream. **Use tools** enables a bounded model-driven
   read-only tool loop if the model reports tool support. It can calculate,
   inspect system resources, and, when you explicitly choose a **Project folder**,
   list, read and search supported text files inside that folder for one run.
   No shell execution, unrestricted PC access, network tools or edits.
   The tool loop is limited to four rounds, eight calls, three independent
   parallel reads, bounded results and a per-run cache. Exact failed calls
   aren't repeated. No claim of live model reasoning accuracy is made.
4. Attach a chosen text file or image. Image input uses the selected vision
   model (default qwen3-vl:4b-instruct), after checking its local capability.
   No background image upload or screenshot capture.
5. **Tasks**: create jobs, pause, cancel, export completed results, or add a
   **Follow-up** draft after a selected task succeeds. A failed/cancelled
   predecessor never automatically triggers its successor. Enable automatic
   queue running in Routines for scheduled or released follow-up drafts.
   After restart review paused tasks; project permissions and attachments
   aren't persisted or regranted. A resumed task starts a fresh draft.
6. **Settings → Quiet screen context**: opt in to quiet 1/3-second title
   sampling. Separately opt in to accessible UI labels in supported local
   apps (Notepad, Calculator, Paint). No editable field values; credential
   labels and private window title patterns excluded. App exclusions apply
   before scanning. Context is volatile; attach it explicitly. Responses and
   goals are saved locally and may contain attached information.
   Accessibility scans are throttled, and do not run during AI generation.
   The 1-second option is for titles, not one inference per second.
7. Battery guard defaults on: automatic drafts wait when battery-powered
   or power is unknown. Manual tasks still run. Accessibility scan rate is
   reduced on battery. Type "PC status" for an actual host resource query.
8. Memory only stores facts you explicitly save. Optional spoken replies
   remain available; responses using selected context are not spoken.
   Optional local wake recognition is enabled only for the current session. Stop speech interrupts synthesis.
9. Browser controls use Windows accessibility. Switch to the browser before applying a selected action. Watch finish observes a selected ChatGPT window without focusing it; stop it with the same button or Stop job. UIA support varies by browser.
10. Capture window explicitly attaches a local, in-memory image of a supported non-editable window. Hosted OpenAI text is opt-in; set OPENAI_API_KEY in the process environment. Local context sharing is separately opt-in. Memory can be edited or exported.

Data: %LOCALAPPDATA%\JARVIS (SQLite, startup log). Data is not encrypted at
rest; uninstall preserves it. No migration of old Roamies data. Startup
is opt-in and per-user; no elevated permissions. No signed update feed.

## Verification and limitations

Source and installed desktop smoke tests exercise the real UI with a fixture
model (including tool calls). The native Windows accessibility integration
test uses a synthetic WinForms window and password control. There is still
no live Ollama model benchmark on the user's RTX 5060. Voice and local image
inference depend on user installation. No general OCR, arbitrary desktop input, autonomous external sends, destructive actions, or automatic app rewriting. Browser UIA and wake word require live Windows verification. See RELEASE-1.3.0.md.
No full legacy capability parity. No administrator or credential access.

## Build (Windows x64)

    python -m pip install -r requirements-build.txt
    python -m unittest discover -s tests -v
    python tests/windows_uia_smoke.py
    python main.py --smoke
    python main.py --ui-smoke source-ui.json
    python build_assets.py
    python -m PyInstaller --noconfirm --clean --windowed --name JARVIS --icon build_assets/jarvis.ico --hidden-import pystray._win32 --add-data "build_assets/licenses;licenses" main.py
    makensis installer/jarvis.nsi

Set PYTHONPATH to the standalone folder for the integration script.
The CI installs and launches the packaged app and verifies shortcut targets,
single-instance and uninstall. The setup is unsigned unless signed using a
legitimate configured certificate.

## Provenance

The original sources are licensed AGPL-3.0. The new runtime adapts ideas from
legacy `problem-solving.mjs`, `task-runtime.mjs`, `screen-policy.mjs`,
`screen-semantics.mjs` and `power-policy.mjs`; no upstream JavaScript SDK
or helper executable is bundled. Python/Tk, Pillow, pystray, six, NSIS,
PyInstaller (with bootloader exception) and separately installed Windows and
Ollama are independent components under their own licenses. Build notices and
source URL are included in the package.
