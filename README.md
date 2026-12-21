<p align="center"><img src="docs/images/mark.png" width="72" alt=""></p>
<h1 align="center">Chat-IDE</h1>
<p align="center">A Python IDE for Windows with local code intelligence and optional AI assistance.</p>

<p align="center">
  <a href="https://github.com/parvghai/Chat-IDE/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/parvghai/Chat-IDE?color=424950"></a>
  <a href="https://github.com/parvghai/Chat-IDE/actions/workflows/windows.yml"><img alt="Windows tests" src="https://github.com/parvghai/Chat-IDE/actions/workflows/windows.yml/badge.svg"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-424950"></a>
</p>

<p align="center">
  <a href="https://github.com/parvghai/Chat-IDE/releases/download/v0.4.1/Chat-IDE-v0.4.1-Setup-x64.exe"><strong>Download for Windows 10/11 x64</strong></a> ·
  <a href="docs/guide.md">User guide</a> ·
  <a href="CHANGELOG.md">Release history</a> ·
  <a href="ROADMAP.md">Roadmap</a>
</p>

![Chat-IDE running the inventory example with the Python editor, test output and AI usage panel visible](docs/images/workspace.png)

## v0.5.0 preview

Source builds open a grayscale welcome screen. Start a new project, open a file or folder, clone an HTTPS repository, or generate a reviewed Python starter with an available model. Use **File → Open Example Project** for the inventory demo. Automatic assistance supports local Ollama and optional Codex with per-tab consent. [Read the guide](docs/guide.md).

## Run your first project with the published installer

1. Download the **v0.4.1** installer above. It is unsigned. [Verify its SHA-256 checksum](docs/guide.md#verify-the-installer) before running Setup.
2. Launch **Chat-IDE** from Start. Python, Tkinter, Turtle, Pyright, Node.js and Codex are included.
3. In the bundled inventory project, open `report.py`. Press **F5** to run it or **Ctrl+F5** to run the tests.
4. Set a breakpoint inside `print_report` with **F9**. Press **F6** to debug and **F10** to step through the loop.

## Choose how you work

| Mode | What you can do | Setup |
| --- | --- | --- |
| Python | Get Pyright completions, inspect variables, manage packages and run tests. | No sign-in required. |
| Local AI | Ask about a file, propose edits or generate code with `#Prompt`. | Install [Ollama](https://ollama.com/download/windows) and pull a model such as `qwen2.5-coder:1.5b`. |
| ChatGPT | Request a completion with **Ctrl+Space** or check a line with **Ctrl+.** | Choose **Sign in with ChatGPT** in the AI usage panel and follow the browser prompts. |
| Team | Split planning, coding and review across models. Inspect a multi-file diff before accepting changes. | [Configure roles and test retries](docs/guide.md#team-mode). |

ChatGPT starts **off**. When enabled, Codex uses your own account and quota. Chat-IDE has no paid API fallback. The usage panel shows reported limits and session tokens.

**Before running generated code**, review the changes. Automatic correction runs tests in temporary folders with your Windows permissions. Cloud requests can include code and test output. [Read about account access, local history and execution safety](SECURITY.md).

## Project resources

- [Install from source](docs/guide.md#alternative-source-setup) · [Troubleshooting](docs/guide.md#troubleshooting)
- [Contribute and run tests](CONTRIBUTING.md) · [Report a bug or propose a feature](https://github.com/parvghai/Chat-IDE/issues/new/choose)

Chat-IDE source code is available under the [MIT license](LICENSE). Bundled third-party software retains its own licenses.
