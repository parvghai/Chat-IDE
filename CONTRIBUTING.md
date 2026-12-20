# Contributing to Chat-IDE

[Search existing issues](https://github.com/parvghai/Chat-IDE/issues) before opening a new one. For a larger change, describe the workflow and expected behavior first so contributors can discuss the scope.

## Set up a checkout

Fork the repository, clone your fork and open PowerShell in its root on Windows x64. Install Python 3.14 x64 with `python` on PATH. The setup script downloads the pinned Qt, Pyright and Node dependencies.

```powershell
.\setup.cmd
.\Chat-IDE.cmd
```

## Run the tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m unittest discover -s inventory-app -v
```

The standard tests run without a ChatGPT account or Ollama model. Add regression tests under `tests/` and use fake provider responses. The example project has its own tests.

Optional checks have additional requirements. `smoke.py` uses Ollama. The two `live_*_check.py` scripts send sample tasks to Codex and use subscription quota. `runtime_check.py` targets the installed Windows runtime. These checks are excluded from CI.

## Where to make changes

| Area | Files |
| --- | --- |
| Window, editor and styling | `main.py`, `editor.py`, `theme.qss` |
| Projects, code intelligence and debugging | `workspace.py`, `language.py`, `debug_runner.py` |
| Model connections and suggestions | `providers.py`, `assistance.py` |
| Routing, team edits and retries | `orchestrator.py`, `team_ui.py`, `correction.py` |

## Submit a pull request

- Use a focused branch. Explain what changes for users and list the checks you ran.
- Update the [guide](docs/guide.md) for user-facing changes. For UI changes, show the sample project in a screenshot.
- Preserve explicit cloud opt-in. Avoid sending code or starting billable requests during tests.
- Remove credentials, private paths, transcripts and account details from logs and screenshots. Review [security guidance](SECURITY.md) before posting.
