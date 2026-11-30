#!/usr/bin/env bash
# Start studentaid Studio (http://localhost:8770). Add --open to open the browser.
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
[ -x .venv/bin/python ] || { echo "run studio/setup.sh first (it also checks which tools are missing)"; exit 1; }
exec .venv/bin/python -m studio.server "$@"
