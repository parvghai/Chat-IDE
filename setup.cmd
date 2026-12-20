@echo off
cd /d "%~dp0"
python -m venv .venv || goto failed
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
echo Setup complete. Start Chat-IDE.cmd to open the IDE.
exit /b 0
:failed
echo Setup failed. Check that Python 3.14 is on PATH and pip can access PyPI.
pause
exit /b 1
