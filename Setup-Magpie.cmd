@echo off
setlocal
where py.exe >nul 2>&1
if errorlevel 1 (
  python "%~dp0setup_magpie.py"
) else (
  py -3 "%~dp0setup_magpie.py"
)
pause
