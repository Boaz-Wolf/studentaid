#!/usr/bin/env bash
# One-time setup for studentaid Studio (macOS / Linux): creates .venv in the repo and checks the external tools.
# Installs nothing outside the repo folder. Missing tools are only reported, with the command to install them.
set -euo pipefail
cd "$(dirname "$0")/.."
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

# pick a supported Python (3.10 - 3.12; 3.12 preferred)
PY=""
for c in ${PYTHON:-} python3.12 python3.11 python3.10 python3; do
  [ -n "$c" ] || continue
  command -v "$c" >/dev/null 2>&1 || continue
  if "$c" -c 'import sys; sys.exit(0 if (3,10) <= sys.version_info[:2] <= (3,12) else 1)' 2>/dev/null; then PY=$c; break; fi
done
if [ -z "$PY" ]; then
  echo "python: MISSING  ->  need Python 3.10-3.12 (3.12 recommended); newer versions are not supported yet"
  echo "                     install:  brew install python@3.12     (or https://www.python.org/downloads/)"
  exit 1
fi

if [ ! -x .venv/bin/python ]; then
  echo "creating .venv with $($PY --version)"
  "$PY" -m venv .venv
fi
.venv/bin/pip install -q --upgrade pip
echo "installing python packages (a few minutes the first time)..."
.venv/bin/pip install -q -r studio/requirements.txt -c studio/constraints.txt \
  || .venv/bin/pip install -q -r studio/requirements.txt   # constraints can fail on an unusual platform
echo "python packages: ok"
echo

"$PY" studio/doctor.py && rc=0 || rc=$?
echo
echo "Whisper models (~1.6 GB each) download on the first local transcription."
if [ $rc -eq 0 ] && [ -z "${NO_SHORTCUT:-}" ]; then
  .venv/bin/python studio/make_shortcut.py || echo "(desktop icon skipped)"
fi
if [ $rc -eq 0 ]; then echo "Ready. Start with: ./studio.sh --open   (or double-click 'studentaid Studio.command')"; fi
exit $rc
