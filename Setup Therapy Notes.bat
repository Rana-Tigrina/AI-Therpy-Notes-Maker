@echo off
cd /d "%~dp0"
echo One-time setup installs Python packages, then lets you choose your models.
py -3.12 -m venv .venv || goto failed
.venv\Scripts\python.exe -m pip install -r requirements-local.txt || goto failed
.venv\Scripts\python.exe prepare.py --choose || goto failed
pause
exit /b 0
:failed
echo Setup did not finish. Check that Python 3.12 is installed and you are online.
pause
exit /b 1
