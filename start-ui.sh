#!/bin/sh
# One command to start the Agent Harness UI. Works right after "Download ZIP" or "git clone".
#   ./start-ui.sh            macOS / Linux   (macOS: double-click "Start Harness.command")
# It creates .venv, installs duckdb, pyyaml and streamlit, and opens http://localhost:8501.
# New runs need OpenCode (npm install -g @opencode/cli) and an OpenRouter key; existing runs can be viewed without both.
cd "$(dirname "$0")" || exit 1
PORT="${HARNESS_UI_PORT:-8501}"

if [ ! -x .venv/bin/python ]; then
  echo "Setting up the Python environment (first start only) ..."
  if command -v uv >/dev/null 2>&1; then uv venv -q .venv; else python3 -m venv .venv; fi || { echo "Python 3.10+ is required: https://www.python.org/downloads/"; exit 1; }
fi
if ! .venv/bin/python -c "import duckdb, yaml, streamlit" >/dev/null 2>&1; then
  echo "Installing dependencies (first start only, about a minute) ..."
  if command -v uv >/dev/null 2>&1; then uv pip install -q --python .venv/bin/python -r requirements.txt -r frontend/requirements.txt
  else .venv/bin/python -m pip install -q -r requirements.txt -r frontend/requirements.txt; fi || { echo "Installation failed."; exit 1; }
fi

command -v opencode >/dev/null 2>&1 || echo "Note: OpenCode is not installed (npm install -g @opencode/cli). You can view runs, but not start new ones."
[ -f .env ] || echo "Note: no .env yet. Enter the OpenRouter key in the UI under 'Einstellungen'."

echo "Agent Harness UI: http://localhost:$PORT   (stop with Ctrl+C)"
[ -n "$HARNESS_UI_NO_BROWSER" ] || ( sleep 3; .venv/bin/python -m webbrowser "http://localhost:$PORT" >/dev/null 2>&1 ) &
exec .venv/bin/python -m streamlit run frontend/app.py --server.headless true --server.port "$PORT" --browser.gatherUsageStats false
