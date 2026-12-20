@echo off
cd /d "%~dp0"
python -m venv .venv || goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
".venv\Scripts\python.exe" install_pyright.py || goto failed
echo Setup complete. Start Chat-IDE.cmd to open the IDE.
exit /b 0
:failed
echo Setup failed. Check Python 3.14 and access to PyPI, npm and GitHub.
pause
exit /b 1
