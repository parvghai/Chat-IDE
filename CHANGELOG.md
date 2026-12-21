# Release history

## [v0.5.1](https://github.com/parvghai/Chat-IDE/releases/tag/v0.5.1)

- Tab accepts the selected Pyright completion or an inline AI suggestion. Autocorrect checks the current line when enabled and after typing or pasting.
- The dark editor uses distinct colors for Python syntax.
- AutoPilot can use selected reference files from another folder in Ask and Edit. ChatGPT asks before sharing these files.
- Review detected dependencies before installing them in a project virtual environment. Setup is available after AI edits and before running, testing or debugging.
- Disconnect stops cloud-backed jobs before further requests. Local-only jobs can continue.
- Codex now initializes its per-user folder on first use and reports the IDE version.
- Ollama suggestions use structured output. The suggestion bar shows which provider responded.
- Switching projects clears unsent prompts, commands and searches. Cancelling leaves tabs open, and saving during a switch includes the new file in the restored session.

## [v0.5.0](https://github.com/parvghai/Chat-IDE/releases/tag/v0.5.0)

- Added a welcome screen with optional session restore, recent projects, pinning and Git cloning.
- Added new project and AI-assisted `main.py` creation with preview before saving.
- Enabled local Ollama suggestions and Autocorrect. Automatic assistance now remembers each open tab’s choice and shows provider status.

## [v0.4.1](https://github.com/parvghai/Chat-IDE/releases/tag/v0.4.1)

- Bundled the native Codex client with the Windows installer.
- Added browser sign-in from the AI usage panel. Existing Codex sessions can be reused.
- Added a disconnect control for the current IDE session.

## [v0.4.0](https://github.com/parvghai/Chat-IDE/releases/tag/v0.4.0)

- Added local Pyright completions and diagnostics, a graphical debugger and project search.
- Added interpreter selection, virtual environments, package management and session restore.
- Included Tkinter and Turtle in the standalone Python runtime.

## [v0.3.0](https://github.com/parvghai/Chat-IDE/releases/tag/v0.3.0)

- Introduced the standalone Windows installer.
- Added Codex completion suggestions and opt-in syntax correction.

## [v0.2.0](https://github.com/parvghai/Chat-IDE/releases/tag/v0.2.0)

- Released the Windows Python editor with local Ollama and optional ChatGPT routing.
- Added multi-file planning, coding and review with bounded test and repair attempts.
