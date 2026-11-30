@echo off
rem Start studentaid Studio on Windows (http://localhost:8770). Add --open to open the browser.
cd /d "%~dp0"
set "PATH=%USERPROFILE%\.local\bin;%LOCALAPPDATA%\Microsoft\WinGet\Links;%PATH%"
if not exist ".venv\Scripts\python.exe" (
  echo run studio\setup.ps1 first
  exit /b 1
)
".venv\Scripts\python.exe" -m studio.server %*
