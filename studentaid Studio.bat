@echo off
rem Double-click to start studentaid Studio on Windows.
rem First run: installs what's needed (studio\setup.ps1). Then starts the server and opens the browser.
rem Close this window (or press Ctrl+C) to stop the studio.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First run: setting up studentaid Studio ^(a few minutes^)...
  powershell -NoProfile -ExecutionPolicy Bypass -File studio\setup.ps1
  if errorlevel 1 (
    echo.
    echo Setup did not finish - see the messages above. Tell Claude, or run: powershell -File studio\setup.ps1
    pause
    exit /b 1
  )
)
echo Starting studentaid Studio at http://localhost:8770  (close this window to stop it)
rem full path: a bare "studio.bat" is not found when NoDefaultCurrentDirectoryInExePath is set (e.g. started from Claude Code)
call "%~dp0studio.bat" --open
