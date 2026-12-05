#!/bin/sh
# Live demo for the pitch: starts the UI with an EMPTY knowledge base in a temporary folder,
# so the harness asks every open question again. Your real knowledge/decisions.md is not touched.
#   ./demo.sh
cd "$(dirname "$0")" || exit 1
HARNESS_KNOWLEDGE_DIR="$(mktemp -d)"
export HARNESS_KNOWLEDGE_DIR
echo "Demo mode: empty knowledge base in $HARNESS_KNOWLEDGE_DIR"
exec ./start-ui.sh
