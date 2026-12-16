@echo off
setlocal
cd /d "%~dp0"
if not exist "frontend\dist\index.html" (
  call npm.cmd --prefix frontend ci || goto fail
  call npm.cmd --prefix frontend run build || goto fail
)
py -3.12 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install --upgrade pip==26.3 || goto fail
.venv\Scripts\python.exe -m pip install -r desktop\requirements.txt || goto fail
.venv\Scripts\python.exe desktop\windows.py || goto fail
echo For local coaching use Set up Qwen3 in Tempo settings.
pause
exit /b 0
:fail
echo Setup failed. See MIGRATION.md and the errors above.
pause
exit /b 1
