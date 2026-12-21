# Account and execution safety

Chat-IDE is a desktop application. It has no central sign-in service, token relay, publisher account connection or remote API for other installations. The app talks to Ollama on 127.0.0.1 and to a local Codex CLI subprocess over standard input and output.

ChatGPT is optional and disabled on startup. When enabled, the subprocess uses the current operating system user's default .codex directory. On first use the app creates this folder if it is missing. The app ignores inherited CODEX_HOME overrides and excludes OpenAI and Codex API key variables from that subprocess. It checks for ChatGPT authentication before sending inference requests. Codex manages its own login, credentials and service configuration. Use a trusted installation and verify the account with `codex login status`.

Anyone with access to the same unlocked Windows account can potentially use that account's existing sessions. Use separate Windows profiles on shared machines and run `codex logout` when needed. In v0.5.1, disconnecting cancels cloud-backed jobs, including remaining Team stages. A running local stage may take time to stop. It does not sign you out of Codex or withdraw previously submitted requests.

The active file, prompts, recent conversation, selected team files, generated changes and test output may be sent to a provider depending on the action. Keep secrets out of code and prompts. Only use trusted local models, projects, executables and Codex configurations. Quota checks cannot control external billing settings.

Line assistance uses the current line, up to 1,200 characters before it and 800 characters after it, plus any syntax diagnostic. Select an installed Ollama model to keep requests local. With Auto selected, line assistance prefers eligible Codex models when ChatGPT is enabled.

Automatic modes require confirmation for each tab and remember the approved model until you close the tab, choose Manual or change the approval. The toolbar identifies the provider. Changing the chat model alone does not change an existing automatic approval. Disconnect ChatGPT to revoke automatic Codex access across all tabs.

Python execution, PowerShell and automatic testing run with your Windows permissions. Temporary test directories do not isolate the process from your machine, files or network. Review generated code before running it. Leave automatic execution off for untrusted projects. Use an isolated environment if needed.

Never redistribute your working directory, virtual environment, login files or screenshots of account data. Distribute clean tagged release archives. Avoid posting secrets in issues or logs.

The Windows installer includes the signed native OpenAI Codex 0.170.0 executable and its notices. Sign-in uses the Codex-managed browser callback. Disconnect stops new cloud routing without deleting the user's saved CLI login. To sign out of the shared Codex profile entirely, close Chat-IDE and run `& "$env:LOCALAPPDATA\Programs\Chat-IDE\tools\codex\codex.exe" logout` in PowerShell for a default installation. This also signs out other clients using that profile.

Project paths, interpreter selections and recent chat transcripts are stored in plain text under `%LOCALAPPDATA%\Chat-IDE\workspace-v1.json` for the current Windows user. Clear project chats from History. To skip reading and writing sessions, start the app with the environment variable CHAT_IDE_TEMP_SESSION set to 1. ChatGPT authorization and auto-assistance opt-ins are not restored. Only open trusted projects and interpreters. Local analysis can invoke Python, and installing packages can execute package code.
