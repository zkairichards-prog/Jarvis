# JARVIS 1.7.0

Adds optional Python unittest verification of proposed edits in a temporary
project copy. The user explicitly approves execution; project code runs with
the user's permissions. This is not a security sandbox. Requires a separately
installed Python interpreter when using the packaged app. Discovery is bounded
to supported text files and a 120-second maximum. Empty test suites fail.
The agent's tool budget increases to eight rounds and sixteen calls.

This is an incremental port. Full legacy parity remains unverified. Existing
startup settings recovery is retained. No Roamies runtime is required.
