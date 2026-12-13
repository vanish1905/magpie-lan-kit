@echo off
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0MagpieLAN.ps1"
if errorlevel 1 pause
