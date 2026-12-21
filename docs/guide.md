# Chat-IDE user guide

[Overview](../README.md) · [First session](#a-first-session) · [Team mode](#team-mode) · [Troubleshooting](#troubleshooting)

Chat-IDE is a Windows Python editor with local code intelligence, a graphical debugger, project environments, optional AI assistance and a multi-file repair loop. You can run Python without connecting any model.

## Install on Windows

**Recommended for Windows 10/11 x64** · [Download the v0.5.1 installer](https://github.com/parvghai/Chat-IDE/releases/download/v0.5.1/Chat-IDE-v0.5.1-Setup-x64.exe). Close any running Chat-IDE windows before upgrading. Run Setup and open Chat-IDE from Start. The unsigned installer includes Python 3.14.11, Tkinter, Turtle, pip, Qt, a private Node runtime for Pyright and native Codex 0.170.0. No separate Python, Node.js or Codex installation is required. Windows may show a SmartScreen warning. Compare the published SHA-256 checksum before running.

### Verify the installer

Download the [checksum file](https://github.com/parvghai/Chat-IDE/releases/download/v0.5.1/Chat-IDE-v0.5.1-Setup-x64.exe.sha256) alongside the installer. In PowerShell, open the download folder and run

```powershell
Get-FileHash .\Chat-IDE-v0.5.1-Setup-x64.exe -Algorithm SHA256
Get-Content .\Chat-IDE-v0.5.1-Setup-x64.exe.sha256
```

Compare all 64 hexadecimal characters, ignoring capitalization. If they differ, stop and download both files again from the same GitHub release. The checksum verifies file integrity. The installer has no publisher signature.

### Alternative source setup

1. Install [64-bit Python 3.14](https://www.python.org/downloads/windows/) and enable the option to add Python to PATH.
2. Download `Chat-IDE-v0.5.1-Windows.zip` from [Releases](https://github.com/parvghai/Chat-IDE/releases/latest) and extract it to a writable folder.
3. Run **setup.cmd** once. It creates a virtual environment and downloads PySide6 Essentials, Pyright and Node. This requires access to PyPI, npm and GitHub.
4. Open **Chat-IDE.cmd**. The welcome screen opens before any project.

### Connect your models

For local AI, install [Ollama for Windows](https://ollama.com/download/windows), start it and run `ollama pull qwen2.5-coder:1.5b` in PowerShell, or install another compatible local coding model. Refresh the IDE connections after downloading. The release contains no model weights.

Select **Sign in with ChatGPT** under AI usage. If you have an existing ChatGPT session in Codex, the IDE can reuse it. Otherwise complete sign-in in your browser and return to the IDE. Your available models and quota load automatically. Use **Disconnect** to disable cloud requests for this session. In v0.5.1 this also cancels cloud-backed jobs, including pending Team reviews. Already submitted requests can still count against quota. This leaves your local Codex login intact. Check your account billing settings before enabling cloud usage.

The Windows installer bundles the native client. Source installations require a separate [Codex CLI](https://github.com/openai/codex) for cloud features. Never paste passwords, API keys, cookies or login codes into AutoPilot. No publisher credentials are provided. See [account and execution safety](../SECURITY.md).

## A first session

- Choose **New Project** to create a folder and an empty main.py. You can open environment setup to create a virtual environment. **Open File** uses the file’s folder for commands without replacing the saved project session.
- **Clone Repository** requires Git for Windows and a trusted HTTPS repository URL. Choose a parent folder where the destination does not exist.
- **Create with AI** sends your description to the chosen model and opens a proposed main.py edit. Review it before accepting and saving. Team mode is available after you open more Python files.
- Choose **File → Welcome** or Ctrl+Alt+Home to switch projects. Pin or remove recent entries without deleting any files. In v0.5.1, switching projects clears unsent prompts, commands and search text. Enable **Restore last project on startup** to reopen a saved project directly.
- Open the inventory example from **File → Open Example Project**. F5 runs the active file. Ctrl+F5 runs unittest discovery on saved files in the project folder. Save other tabs first.
- Ctrl+N creates a file. Type `#Prompt Write a Python function to count words` on its own line and press Enter. Accept changes in memory, undo with Ctrl+Z or save with Ctrl+S.
- Ask uses the active file and recent chat. Edit proposes a full replacement for the active file. Start a new conversation with + to clear context. Keep files under 14,000 characters for AI use.
- Ctrl+Shift+O opens a project folder. Ctrl+Shift+E toggles Explorer. Ctrl+L toggles AutoPilot and Ctrl+U toggles usage.
- Each terminal command runs in a fresh Windows PowerShell process. Run and tests use the selected Python interpreter. Commands and Python files execute with your Windows permissions. Run only trusted code.

## Project context and dependencies

- In **Ask** or **Edit**, use **+ Project files** to include unopened files, including files in another folder. Change the context folder without switching the active project. Use `@src/helper.py` or `@"folder name/helper.py"` for one request. Paths are relative to the selected context folder. Only the active editor is changed by Edit.
- Selected files may include unsaved edits. Review the selection before sharing with ChatGPT. The limit is eight files and 12,000 characters combined. Hidden, private and linked files are excluded. Avoid storing secrets in source files. Starting a new chat or changing projects resets the selection.
- After an accepted AI change, or before Run, tests and debugging, the IDE checks project dependencies. Use **Tools → Install project dependencies** (Ctrl+Alt+I) to scan manually. Review the list and choose **Install and continue** to set up a project virtual environment and install PyPI wheels. Skip or cancel to avoid downloading packages. Install only in trusted projects.
- Common imports and package names with version constraints in requirements.txt or project.dependencies in pyproject.toml are supported. Add unfamiliar import distributions to requirements.txt. Direct URLs, install options, environment markers and source-only distributions require manual review. Open the project as a folder for automatic setup.

## Development tools

| Action | How to use it |
|---|---|
| Local IntelliSense | Type a dot or two identifier characters, or press Ctrl+J. Use the arrow keys to select a completion and Tab to insert it. Without a popup or AI suggestion, Tab indents. Pyright runs locally without AI quota. |
| Diagnostics | Hover over an underlined line or press Ctrl+Shift+M for issues in open tabs. Double-click to jump. |
| Debugger | Click the gutter or press F9 on an executable line. F6 starts or continues, F10 steps over, F11 steps into and Shift+F11 steps out. Inspect variables and the call stack in the debugger panel. Shift+F5 stops. Save project files before debugging. |
| Interpreter | Click Python in the status bar or press Ctrl+Alt+P. Choose a trusted Python executable per project. |
| Virtual environments | Choose Create venv to make a new environment under the current project. Use the dropdown to switch back. |
| Packages | Select an interpreter, then list, install, upgrade or remove packages. Use a project environment for local wheels and project dependencies. |
| Search | Ctrl+Shift+F searches text files and open buffers in the project. Double-click a match. Skips hidden folders, common dependency and build folders, and files over 2 MB. Shows up to 1,000 matches. |
| Sessions | Reopening a project restores saved tabs, cursor positions, breakpoints, interpreter and panel widths. Save unsaved work before closing. |
| Local chat history | Ctrl+Shift+H or History shows the current chat and up to 25 recent project transcripts, with an option to clear them. History is saved locally on project changes and normal exit. Restored transcripts do not enter new AI prompts automatically. |

## Suggestions and autocorrect

The toolbar starts in **Manual** mode. Select an installed Ollama model for local assistance. With **Auto**, assistance prefers an eligible Codex model when ChatGPT is enabled, otherwise it uses the first available local model.

- Press **Ctrl+Space** at the end of a line to request a continuation or **Ctrl+.** to check the current line. **Tab** accepts a proposal and **Esc** dismisses it.
- Choose **Auto suggest** or **Autocorrect** and confirm the provider for this Python tab. The toolbar shows Local, Codex or Paused. In v0.5.1, the suggestion row also identifies the responding provider. Local line assistance requires an Ollama version with structured output support. Hover for the model. Re-select a mode to change the approved provider.
- Automatic modes wait 1.8 seconds after typing. Codex checks are limited to one automatic request per 30 seconds. Nearby code goes to the approved provider. Codex uses subscription quota.
- Autocorrect checks the current line when enabled and after typing or pasting. It checks syntax errors. Use Ctrl+. for misspellings such as prnit(42). It can insert or delete one punctuation character when the file then compiles. Other proposals require confirmation. Press **Ctrl+Z** to undo.
- Switching back to an approved tab restores its mode. New tabs start in Manual. Disconnecting revokes automatic Codex access. Approval never persists across restarts.

## Connections

The default is local generation with Ollama on 127.0.0.1:11434. Install models separately with Ollama. The local model used for testing was qwen2.5-coder:1.5b. This small model can make mistakes. Check changes before saving.

ChatGPT is off at every launch. Once enabled, the IDE checks the signed-in Codex account, model availability and limits every two minutes. No paid API transport is included. The $0 API label represents this app's API charges only. Provider billing settings are outside the IDE's control. Leave ChatGPT unchecked for local-only inference.

With cloud enabled, Auto chooses one model per prompt. Economy prefers local, Quality prefers the first eligible Codex model, and Balanced uses Codex for long prompts and selected review, debugging and refactoring keywords. Select a model manually to override. Model availability and limits can change between checks. The app declines Codex generation when quota is unknown, less than or equal to 10% remains in a reported window, or paid credits are detected. Failed requests can be retried manually. Session counts sum reported tokens for completed requests. The chart shows the last 18.

## Team mode

Open the Python files you want to change in the project folder. Use tab order to place dependencies first. Choose **Team** in the Ask/Edit menu, enter one task and press Enter. Pick up to eight open files totaling 12,000 characters, including unsaved edits. Team uses its own role and model choices.

Local only runs sequentially. To split work, first enable **Include ChatGPT**. Choose ChatGPT for planning and review with Ollama coding, or reverse those roles. For N files the first option plans N+1 Codex requests and the reverse plans N. The selected files, prompt and generated work can be sent to Codex. There is no paid API fallback.

Planning runs once. The coder then sees prior proposed changes. Review of each file can overlap coding of the next. The last review includes all proposed files. Review notes are advisory and earlier files are not automatically revised. Stop, invalid Python, or provider failure cancels the batch without applying any edits. Already submitted requests can still consume quota.

Inspect the diff and review notes in each tab before accepting or rejecting the batch. Acceptance changes editor buffers only. Save each changed tab before running tests. Each file has its own undo history.

### Automatic correction

Select **Team**, enter a task and choose **ChatGPT plans and reviews · Local codes** with Qwen. Select source tabs, required Python dependencies and fixed unittest tabs named test_*.py. Choose **Test and repair existing code** to check current buffers first, or **Generate, test and correct** to start with planning and generation. **Review only** retains the original manual approval workflow and does not execute generated code.

Automatic modes run the selected tests in fresh temporary copies using the selected project interpreter. Only use trusted projects. These copies run with your Windows account permissions and do not provide a security sandbox. No project data files or unselected modules are copied. The reviewer receives the selected sources, tests and a test output excerpt. The coder receives the review and a test output excerpt. Check the selection for sensitive information.

The default limit is two correction rounds after the first check. Pick one to three. Test failures or reviewer objections trigger another round. Only passing tests plus reviewer approval open the batch diff. Zero runnable tests, timeouts (30 seconds per run), quota blocks and exhausted attempts stop the job without applying edits. Each additional review uses subscription quota when ChatGPT is reviewing. The dialog shows the maximum request count.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| No local models appear | Start Ollama and run `ollama list` in PowerShell. If empty, pull a model, then refresh AI usage. |
| ChatGPT is off after restarting | Cloud access resets on launch. Sign in from AI usage or enable Include ChatGPT for an existing session. |
| Codex generation is unavailable | Check the account and quota in AI usage. See [Connections](#connections) for the conditions that block a request. Local editing remains available. |
| A package imports in one project but fails in another | Check the interpreter in the status bar with Ctrl+Alt+P. Install the package in the selected environment. |
| Team mode finds no tests | Select the required source and test tabs. Use unittest files matching `test_*.py` and include their dependencies. |

For development setup and the current test commands, see [Contributing](../CONTRIBUTING.md).
