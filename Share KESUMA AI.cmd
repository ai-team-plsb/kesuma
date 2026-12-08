@echo off
rem Double-click to share the prototype. Keep this window open; close it to stop sharing.
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0share.ps1"
pause
