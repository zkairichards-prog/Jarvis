# JARVIS 1.8.0

Standalone desktop update focused on coding, local model selection and daily work.

- Source tools now locate Python definitions and references and retrieve numbered pages of selected files. Results are static matches, not language-server resolution.
- The agent can inspect bounded source excerpts, propose exact edits and test the combined edit overlay after approval. Tests execute trusted project code with the user's permissions in a temporary copy, not a security sandbox.
- Optional local tool-model selection is off by default. When enabled, JARVIS checks installed model capabilities and reports the selected tag. It never falls back to a hosted model.
- Commitments can be recorded, completed and given a one-time local reminder.
- Retains settings recovery and the standalone application and installer identity. No Roamies service is needed.

## Limits

This does not establish full parity with legacy JARVIS. General desktop automation, full web search and integrations, visual understanding accuracy, voice recognition and browser interaction on the user's hardware remain unverified or partial. Model reasoning depends on the selected model. There is no automatic deployment of self-modifications. The installer is unsigned unless a legitimate certificate is configured and verification confirms it. See the Windows CI run for hosted runner checks.
