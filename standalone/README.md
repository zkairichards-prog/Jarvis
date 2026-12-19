# JARVIS Standalone 1.0.0

This is a new independent Windows desktop implementation. It does not import,
launch or discover the legacy app, its data, Node, or its model SDK. It uses
Python/Tk, SQLite, Windows System.Speech and a local Ollama HTTP endpoint.
Ollama and a compatible local model must be installed separately. The app
runs as the current user and stores its data under LocalAppData/JARVIS.

## Scope

This initial implementation supports local streamed chat/draft jobs, persistent
memory, paused crash recovery, scheduled draft queues, push-to-talk through
Windows speech recognition, optional spoken replies, and quiet foreground
window-title context with exclusions. It does not yet provide the legacy
visual/OCR pipeline, full desktop automation, browser agents, provider
integrations, or a worker that survives closing the app. Scheduled jobs are
queued for review while the app is open. No external sends or purchases are
implemented. No automatic migration is performed.

## Build and test

On Windows x64 install Python 3.12, NSIS and the pinned build dependency:

    python -m pip install -r requirements-build.txt
    python -m unittest discover -s tests -v
    python main.py --smoke
    python -m PyInstaller --noconfirm --clean --windowed --name JARVIS main.py
    makensis installer/jarvis.nsi

The NSIS installer is per-user and registers JARVIS. Uninstall retains user
data. The GitHub Actions workflow tests installation, launch and removal on
a Windows runner. Installers are unsigned unless separately signed with a
legitimate code-signing certificate.

## Provenance

The standalone Python, NSIS and workflow files were written for this project.
No source from the previous Roamies-based implementation is copied into this
package. Python/Tk, PyInstaller (including its bootloader exception), NSIS,
Windows speech and Ollama remain independent components under their respective
licenses. Review their notices when redistributing a bundled build. The old
repository remains separately licensed under AGPL-3.0; its existing notices
must remain with any distribution of that code.
