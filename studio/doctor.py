#!/usr/bin/env python3
"""Check that everything studentaid Studio needs is installed, and say how to install what is missing.

Standard library only, so it runs before the virtual environment exists:
    python3 studio/doctor.py            (macOS / Linux)
    py -3.12 studio\\doctor.py          (Windows)
Options:  --json   machine-readable output (for Claude / scripts)
          --quiet  print only problems
Exit code: 0 = ready to run, 1 = a required tool is missing.
Nothing is installed or changed by this script.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"
PY_MIN, PY_MAX = (3, 10), (3, 12)  # tested on 3.12; ctranslate2 4.9 has no wheels for newer versions
VENV_PY = REPO / ".venv" / ("Scripts/python.exe" if WIN else "bin/python")

_la = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
_pf = [Path(os.environ[v]) for v in ("ProgramFiles", "ProgramFiles(x86)") if v in os.environ]
EXTRA_DIRS = [Path.home() / ".local/bin", Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
if WIN:
    EXTRA_DIRS = [Path.home() / ".local/bin", _la / "Microsoft/WinGet/Links", _la / "Programs/claude"] + \
                 [p / "cloudflared" for p in _pf] + [p / "ffmpeg/bin" for p in _pf]

# how to install each tool: {tool: {"mac": cmd, "win": cmd}}  (shown to the user; Claude asks before running it)
INSTALL = {
    "python": {"mac": "brew install python@3.12", "win": "winget install -e --id Python.Python.3.12",
               "note": "Python 3.10 - 3.12 is required (3.12 recommended). Newer versions (3.13+) are not supported yet."},
    "ffmpeg": {"mac": "brew install ffmpeg", "win": "winget install -e --id Gyan.FFmpeg",
               "note": "Provides ffmpeg and ffprobe. On Windows, open a NEW terminal afterwards so PATH updates."},
    "chrome": {"mac": "brew install --cask google-chrome", "win": "winget install -e --id Google.Chrome",
               "note": "Renders the summary PDF. Microsoft Edge (already on Windows) also works."},
    "claude": {"mac": "curl -fsSL https://claude.ai/install.sh | bash",
               "win": "irm https://claude.ai/install.ps1 | iex",
               "note": "The Claude Code command line (not the desktop app). Afterwards run `claude` once and sign in "
                       "with a Claude Pro/Max account; the studio runs it in the background for the summaries."},
    "cloudflared": {"mac": "brew install cloudflared", "win": "winget install -e --id Cloudflare.cloudflared",
                    "note": "Optional: only for transcribing on Google Colab's free GPU."},
    "setup": {"mac": "studio/setup.sh", "win": "powershell -ExecutionPolicy Bypass -File studio\\setup.ps1", "note": ""},
    "brew": {"mac": '/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"',
             "win": "", "note": "Homebrew, the macOS package manager the commands above use."},
}


def find(name: str) -> str | None:
    found = shutil.which(name)
    for d in EXTRA_DIRS:
        found = found or shutil.which(name, path=str(d))
    return found


def find_chrome() -> str | None:
    cands = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    for base in _pf + [_la]:
        cands += [str(base / "Google/Chrome/Application/chrome.exe"), str(base / "Microsoft/Edge/Application/msedge.exe")]
    cands += [shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("microsoft-edge")]
    return next((c for c in cands if c and Path(c).exists()), None)


def run(cmd: list[str], timeout: int = 20) -> str:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        return (p.stdout or "") + (p.stderr or "")
    except (OSError, subprocess.TimeoutExpired):
        return ""


def check_all() -> list[dict]:
    """Each result: name, required, ok, detail, fix (install command or ''), note."""
    res = []

    def add(name, required, ok, detail, fix_key=None):
        fix = INSTALL.get(fix_key or name, {})
        res.append({"name": name, "required": required, "ok": ok, "detail": detail,
                    "fix": "" if ok else fix.get("win" if WIN else "mac", ""), "note": "" if ok else fix.get("note", "")})

    v = sys.version_info[:2]
    add("python", True, PY_MIN <= v <= PY_MAX, f"{sys.version.split()[0]} ({sys.executable})")

    for t in ("ffmpeg", "ffprobe"):
        p = find(t)
        add(t, True, bool(p), p or "not found", "ffmpeg")

    c = find_chrome()
    add("chrome", True, bool(c), c or "not found")

    cl = find("claude")
    if not cl:
        add("claude", True, False, "not found")
    else:
        out = run([cl, "auth", "status"])
        try:
            logged = bool(json.loads(out).get("loggedIn"))
        except (json.JSONDecodeError, AttributeError):
            logged = False
        if logged:
            add("claude", True, True, f"{cl} (signed in)")
        else:
            res.append({"name": "claude", "required": True, "ok": False, "detail": f"{cl} is installed but not signed in",
                        "fix": "claude", "note": "Run `claude` in a terminal once and sign in with your Claude account."})

    cf = find("cloudflared")
    add("cloudflared", False, bool(cf), cf or "not installed (only needed for Colab transcription)")

    if VENV_PY.exists():
        out = run([str(VENV_PY), "-c", "import importlib.util as u; m=[n for n in ('fastapi','uvicorn','multipart','faster_whisper','ctranslate2','pypdf','yt_dlp') if not u.find_spec(n)]; print('ok' if not m else 'missing: '+', '.join(m))"])
        add("python packages", True, "ok" in out, "installed in .venv" if "ok" in out else (out.strip() or "missing or broken") + ": run the setup",
            "setup")
    else:
        res.append({"name": "python packages", "required": True, "ok": False, "detail": ".venv not created yet",
                    "fix": "powershell -ExecutionPolicy Bypass -File studio\\setup.ps1" if WIN else "studio/setup.sh", "note": ""})

    if MAC and not find("brew") and any(not r["ok"] and r["required"] and r["fix"].startswith("brew") for r in res):
        res.append({"name": "brew", "required": False, "ok": False, "detail": "Homebrew not found (the install commands above use it)",
                    "fix": INSTALL["brew"]["mac"], "note": INSTALL["brew"]["note"]})
    return res


def main() -> int:
    quiet, as_json = "--quiet" in sys.argv, "--json" in sys.argv
    res = check_all()
    ready = all(r["ok"] for r in res if r["required"])
    if as_json:
        print(json.dumps({"platform": "windows" if WIN else "macos" if MAC else "linux", "ready": ready, "checks": res},
                         ensure_ascii=False, indent=2))
        return 0 if ready else 1
    for r in res:
        if r["ok"] and quiet:
            continue
        tag = "ok" if r["ok"] else ("MISSING" if r["required"] else "optional")
        print(f"{r['name']:16} {tag:9} {r['detail']}")
        if not r["ok"]:
            if r["fix"]:
                print(f"{'':16} install:  {r['fix']}")
            if r["note"]:
                print(f"{'':16} {r['note']}")
    print("\nReady." if ready else "\nNot ready: install the MISSING items above, then run this check again.")
    return 0 if ready else 1


if __name__ == "__main__":
    sys.exit(main())
