# JARVIS 1.6.0 coding update

Existing project files can now be edited through a proposed exact replacement.
The user reviews a unified diff and approves the change. A content hash rejects
stale files, an original backup is retained in the JARVIS data directory, and
the written bytes are checked. New files remain exclusive creations.
Python proposals receive syntax and compilation checks without execution.

The model still cannot execute arbitrary commands or run project tests.
Static compilation does not establish behavioral correctness. The old app
has broader execution and integration capabilities. Equal raw intelligence
requires matched model weights, settings and real task measurements; no such
comparison has been performed on the user's PC.

Run python -m unittest discover -s tests -v and python main.py --smoke.
Windows CI covers packaged startup, installation and uninstall. No Roamies
runtime is used by the standalone app. Installer is unsigned without a
legitimate signing certificate.
