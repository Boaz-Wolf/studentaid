# One-time setup for studentaid Studio on Windows.
# Run:  powershell -ExecutionPolicy Bypass -File studio\setup.ps1 [-Yes]
#
# 1. Finds the tools the studio needs (Python 3.10-3.12, ffmpeg, cloudflared, Claude Code, Chrome or Edge).
#    Missing ones are installed with winget / the official Claude Code installer, after ONE confirmation
#    (-Yes = already confirmed, e.g. Claude asked the user first). Without a console to ask in, it only reports.
# 2. Creates .venv in this folder and installs the pinned Python packages.
# 3. Runs the check (studio\doctor.py) and puts a "studentaid Studio" icon on the Desktop (skip: set NO_SHORTCUT=1).
# Exit code 0 = the studio can start (signing in to Claude Code may still be needed: the setup says so).
param([switch]$Yes)
$ErrorActionPreference = "Continue"
Set-Location (Split-Path -Parent $PSScriptRoot)

function Update-Path {  # pick up PATH changes made by installers, without a new terminal
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" + [Environment]::GetEnvironmentVariable("Path", "User") +
    ";$env:USERPROFILE\.local\bin;$env:LOCALAPPDATA\Microsoft\WinGet\Links;${env:ProgramFiles(x86)}\cloudflared;$env:ProgramFiles\cloudflared"
}

function Find-Python {  # a supported Python (3.10 - 3.12; 3.12 preferred). Anaconda / 3.13+ on PATH are skipped.
  $hasPy = [bool](Get-Command py -ErrorAction SilentlyContinue)
  foreach ($v in "3.12", "3.11", "3.10") {
    if ($hasPy) {
      & py "-$v" -c "pass" 2>$null
      if ($LASTEXITCODE -eq 0) { return @("py", "-$v") }
    }
    $p = "$env:LOCALAPPDATA\Programs\Python\Python$($v -replace '\.', '')\python.exe"
    if (Test-Path $p) { return @($p) }
  }
  if (Get-Command python -ErrorAction SilentlyContinue) {
    & python -c "import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)" 2>$null
    if ($LASTEXITCODE -eq 0) { return @("python") }
  }
  return $null
}

function Test-Tool([string]$name) { [bool](Get-Command $name -ErrorAction SilentlyContinue) }
function Test-Browser {
  foreach ($b in "$env:ProgramFiles\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Google\Chrome\Application\chrome.exe",
                 "$env:LOCALAPPDATA\Google\Chrome\Application\chrome.exe", "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
                 "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe") { if (Test-Path $b) { return $true } }
  return $false
}

Update-Path

# ---- 1. external tools ----
$missing = [ordered]@{}
if (-not (Find-Python))          { $missing["Python 3.12"] = "winget:Python.Python.3.12" }
if (-not (Test-Tool "ffmpeg"))   { $missing["ffmpeg"] = "winget:Gyan.FFmpeg" }
if (-not (Test-Tool "cloudflared")) { $missing["cloudflared (Colab transcription)"] = "winget:Cloudflare.cloudflared" }
if (-not (Test-Tool "claude"))   { $missing["Claude Code (command line)"] = "claude" }
if (-not (Test-Browser))         { $missing["Google Chrome"] = "winget:Google.Chrome" }

if ($missing.Count) {
  Write-Host "Missing: $($missing.Keys -join ', ')"
  $go = [bool]$Yes
  if (-not $go -and -not [Console]::IsInputRedirected) {
    $ans = Read-Host "Install them now? (winget; Claude Code from claude.ai/install.ps1) [Y/n]"
    $go = ($ans -eq "" -or $ans -match "^[yY]")
  }
  if ($go) {
    $winget = Test-Tool "winget"
    foreach ($k in $missing.Keys) {
      $how = $missing[$k]
      Write-Host "installing $k ..."
      if ($how -eq "claude") {
        # the native installer puts claude.exe in %USERPROFILE%\.local\bin (no npm .cmd shim)
        try { Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression } catch { Write-Host "  failed: $_" }
      } elseif ($winget) {
        winget install -e --id ($how -replace "^winget:", "") --accept-package-agreements --accept-source-agreements --silent
        if ($LASTEXITCODE -ne 0) { Write-Host "  winget could not install $k (exit $LASTEXITCODE). If Windows asked for permission, approve it and run the setup again." }
      } else {
        Write-Host "  winget is not available: install $k by hand (winget install -e --id $($how -replace '^winget:', ''))"
      }
    }
    Update-Path
  } else {
    Write-Host "Nothing installed. The commands are listed by the check below."
  }
}

# ---- 2. Python environment ----
$py = Find-Python
if (-not $py) {
  Write-Host "python: MISSING  ->  need Python 3.10-3.12 (3.12 recommended); newer versions are not supported yet"
  Write-Host "                     install:  winget install -e --id Python.Python.3.12   (then run this setup again)"
  exit 1
}
function RunPy { param([string[]]$a) if ($py.Count -gt 1) { & $py[0] $py[1] @a } else { & $py[0] @a } }

if (-not (Test-Path ".venv\Scripts\python.exe")) {
  Write-Host "creating .venv"
  RunPy @("-m", "venv", ".venv")
}
$vpy = ".venv\Scripts\python.exe"
& $vpy -m pip install -q --upgrade pip
Write-Host "installing python packages (a few minutes the first time)..."
& $vpy -m pip install -q -r studio\requirements.txt -c studio\constraints.txt
if ($LASTEXITCODE -ne 0) { & $vpy -m pip install -q -r studio\requirements.txt }

# ---- 3. check, icon ----
$report = & $vpy studio\doctor.py --json | Out-String
& $vpy studio\doctor.py
try { $checks = ($report | ConvertFrom-Json).checks } catch { $checks = @() }
# everything required except signing in to Claude Code (only the user can do that) decides whether the studio can start
$blocking = @($checks | Where-Object { $_.required -and -not $_.ok -and $_.name -ne "claude" })
$claude = $checks | Where-Object { $_.name -eq "claude" }
if (-not $checks) { $blocking = @("doctor") }

if ($blocking.Count -eq 0 -and -not $env:NO_SHORTCUT) { & $vpy studio\make_shortcut.py }
Write-Host "`nWhisper models (~1.6 GB each) download on the first local transcription (not needed with Colab)."
if ($blocking.Count) {
  Write-Host "Not ready: fix the MISSING items above, then run this setup again."
  exit 1
}
if ($claude -and -not $claude.ok) {
  if ($claude.detail -like "*not signed in*") {
    Write-Host "`nOne last step: sign in to Claude Code (needed for the summaries). In a terminal run:  claude"
    Write-Host "and sign in with your Claude Pro/Max account (once)."
  } else {
    Write-Host "`nClaude Code was not found. Install it (irm https://claude.ai/install.ps1 | iex), run 'claude' once and sign in."
  }
}
Write-Host "Ready. Start the studio from the 'studentaid Studio' icon on the Desktop."
exit 0
