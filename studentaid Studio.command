#!/usr/bin/env bash
# Double-click to start studentaid Studio (macOS opens this in Terminal).
# First run: installs what's needed (studio/setup.sh). Then starts the server and opens the browser.
# Close the Terminal window (or press Ctrl+C) to stop the studio.
cd "$(dirname "$0")" || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
PORT=8770

if curl -s -o /dev/null "http://localhost:$PORT/api/state"; then
  echo "Studio is already running - opening it."
  open "http://localhost:$PORT"
  exit 0
fi

if [ ! -x .venv/bin/python ]; then
  echo "First run: setting up studentaid Studio (a few minutes)..."
  studio/setup.sh || { echo; echo "Setup failed - see the messages above."; read -r -p "Press Enter to close."; exit 1; }
  echo
fi

echo "Starting studentaid Studio at http://localhost:$PORT  (close this window to stop it)"
./studio.sh --port "$PORT" --open
