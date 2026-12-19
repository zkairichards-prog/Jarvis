# JARVIS Standalone 1.1.0 — Command Center

An independent Windows x64 personal desktop assistant, using native Python/Tk,
SQLite, Windows speech and loopback Ollama. No Roamies process, sidecar,
settings directory, runtime SDK, Node installation or Roamies service is
needed. The earlier implementation remains untouched and separately licensed.

## Install and use

1. Quit any running standalone JARVIS through its tray menu or Settings.
2. Run the Windows installer and optionally select **Start JARVIS when I sign
   into Windows**. The installer creates desktop and Start menu shortcuts.
3. Launch JARVIS. In **Settings** select a local Ollama text model (default
   qwen3:4b). Ollama is separate; it must be installed and running. No API key
   is needed for local inference. Ctrl+Alt+J opens JARVIS and Ctrl+Alt+X pauses
   the active job when both global shortcuts are available. Model availability is probed asynchronously.
4. In **Command** type a request or press Talk, review recognized text and
   submit. Responses stream. You can attach a chosen text file, image or capped folder listing.
   An optional fast-answer setting requests no model thinking when supported.
   Inference speed is hardware/model dependent and has not been measured on your PC.
   Image input uses the chosen vision model (default qwen3-vl:4b-instruct);
   the local server must explicitly report image capability.
5. **Tasks** queues, pauses, cancels and resumes drafts. A failed or interrupted
   draft is never blindly replayed. Work can continue with the window minimized.
   Close to the tray if available; explicitly Quit to stop work. **Routines**
   creates scheduled text drafts, optionally processed automatically.
6. **Memory** saves facts only with user action. Settings include opt-in quiet
   foreground title awareness and exclusion words/app names. Screen awareness
   is OFF by default, stores no screenshots, and never narrates changes.
   You may attach a recent non-excluded window title to a request; the resulting
   reply may contain that title and is saved locally. Image attachments are
   explicitly selected files, not continuous screenshots.

Local data and startup diagnostics: %LOCALAPPDATA%\JARVIS\startup.log.
Task goals and responses are stored in the local SQLite database; the data is
not encrypted at rest. No migration from legacy Roamies data is attempted.
The installer retains the database on uninstall. Registry startup is per-user,
opt-in, and removable from Settings. No administrator access.

## Tested scope and limitations

The UI smoke exercises the actual Tk window, navigation, privacy state and
queued reply. The reply uses a labeled test fixture, not real Ollama inference.
Windows CI tests install/start/uninstall and verifies desktop/Start menu links.
Model output is text only; no autonomous external sends, purchases, risky
settings, arbitrary command execution or unrestricted application control.
The explicitly requested approved system apps can be launched from chat.
Windows speech and real model inference depend on the user's installation and
are not verified on their PC. This prototype has no built-in browser agent,
UI Automation/OCR, automatic updates or wake word. The manual update status
does not show a misleading error code. This is a foundation, not full
feature parity with the previous app.

## Build and test (Windows x64, Python 3.12, NSIS)

    python -m pip install -r requirements-build.txt
    python -m unittest discover -s tests -v
    python main.py --smoke
    python main.py --ui-smoke source-ui.json
    python build_assets.py
    python -m PyInstaller --noconfirm --clean --windowed --name JARVIS --icon build_assets/jarvis.ico --hidden-import pystray._win32 --add-data "build_assets/licenses;licenses" main.py
    makensis installer/jarvis.nsi

The GitHub Actions workflow independently installs and runs the packaged app
without building or installing the old app. An installer is unsigned unless
actually signed with a configured legitimate code-signing certificate.

## Licensing

Original standalone Python, NSIS and workflow files are project code.
No legacy source is included in the standalone executable. Python/Tk,
PyInstaller (with its bootloader exception), Pillow, pystray, six, NSIS,
Windows and Ollama remain independent components. Source and third-party
notices are bundled by the build; the original repository is AGPL-3.0.
