<p align="center"><img src="docs/images/mark.png" width="72" alt=""></p>
<h1 align="center">Chat-IDE</h1>
<p align="center">A Python IDE for Windows with local code intelligence and optional AI assistance.</p>

<p align="center">
  <a href="https://github.com/parvghai/Chat-IDE/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/parvghai/Chat-IDE?color=424950"></a>
  <a href="https://github.com/parvghai/Chat-IDE/actions/workflows/windows.yml"><img alt="Windows tests" src="https://github.com/parvghai/Chat-IDE/actions/workflows/windows.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-424950"></a>
</p>

<p align="center">
  <a href="https://github.com/parvghai/Chat-IDE/releases/download/v0.5.1/Chat-IDE-v0.5.1-Setup-x64.exe"><strong>Download for Windows 10/11 x64</strong></a> ·
  <a href="docs/guide.md">User guide</a> ·
  <a href="CHANGELOG.md">Release history</a> ·
  <a href="ROADMAP.md">Roadmap</a>
</p>

![Chat-IDE welcome screen with project actions, sample recent projects and optional AI connections](docs/images/welcome.png)

## Get started

1. Download the **v0.5.1** installer above. It is unsigned. [Verify its SHA-256 checksum](docs/guide.md#verify-the-installer) before running Setup.
2. Launch **Chat-IDE** from Start. Python, Tkinter, Turtle, Pyright, Node.js and Codex are included.
3. Choose **New Project** to start with an empty `main.py`, or **Open Folder** to work on an existing project. **Clone Repository** accepts HTTPS URLs and requires Git for Windows.
4. Pin projects you use often. To pick up where you left off, enable **Restore last project on startup**. Return to the welcome screen with **Ctrl+Alt+Home**.

## Try the editor

Choose **File → Open Example Project** and open `report.py`. Press **F5** to run it or **Ctrl+F5** to run its tests. To inspect the loop in `print_report`, set a breakpoint with **F9**, start the debugger with **F6** and step through the code with **F10**.

![Chat-IDE editor showing the inventory example, test results and AI usage panel](docs/images/workspace.png)

## Choose how you work

| Mode | What you can do | Setup |
| --- | --- | --- |
| Python | Get Pyright completions, inspect variables, manage packages and run tests. | No sign-in required. |
| Local AI | Ask about a file, propose edits or generate code with `#Prompt`. | Install [Ollama](https://ollama.com/download/windows) and pull a model such as `qwen2.5-coder:1.5b`. |
| ChatGPT | Request a completion with **Ctrl+Space** or check a line with **Ctrl+.** | Choose **Sign in with ChatGPT** in the AI usage panel and follow the browser prompts. |
| Team | Split planning, coding and review across models. Inspect a multi-file diff before accepting changes. | [Configure roles and test retries](docs/guide.md#team-mode). |

**Create with AI** drafts a Python starter in `main.py`. Review the proposal before accepting and saving it.

For [suggestions and Autocorrect](docs/guide.md#suggestions-and-autocorrect), choose a mode in the editor toolbar and confirm the model for that tab. Each new tab starts in **Manual**. Select an installed Ollama model for local assistance.

ChatGPT starts **off**. When enabled, Codex uses your own account and quota. Chat-IDE has no paid API fallback. The usage panel shows reported limits and session tokens.

**Before running generated code**, review the changes. Automatic correction runs tests in temporary folders with your Windows permissions. Cloud requests can include code and test output. [Read about account access, local history and execution safety](SECURITY.md).

## Project resources

- [Install from source](docs/guide.md#alternative-source-setup) · [Troubleshooting](docs/guide.md#troubleshooting)
- [Contribute and run tests](CONTRIBUTING.md) · [Report a bug or propose a feature](https://github.com/parvghai/Chat-IDE/issues/new/choose)

Chat-IDE source code is available under the [MIT license](LICENSE). Bundled third-party software retains its own licenses.
