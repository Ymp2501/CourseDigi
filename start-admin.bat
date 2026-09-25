@echo off
rem Double-click to open the CourseDigi admin page on this laptop (see DEPLOY.md).
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy\start-admin.ps1"
pause
