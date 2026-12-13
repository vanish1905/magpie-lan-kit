@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0MagpieLAN.ps1" -Lan
if errorlevel 1 pause
