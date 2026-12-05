#!/bin/sh
# Starts OpenCode for this project. Loads the OpenRouter key from .env (never committed)
# and uses a private server, so the key and the permissions apply to this session only.
#   ./start.sh                         interactive, then type: /mission uc1
#   ./start.sh run "/mission uc1"      non-interactive (stops where a human must decide)
cd "$(dirname "$0")" || exit 1
if [ -f .env ]; then set -a; . ./.env; set +a; fi
[ -n "$OPENROUTER_API_KEY" ] || { echo "OPENROUTER_API_KEY is missing. Put it into .env"; exit 1; }
if [ "$1" = "run" ]; then shift; exec opencode run --standalone --agent harness "$@"; fi
exec opencode --standalone "$@"
