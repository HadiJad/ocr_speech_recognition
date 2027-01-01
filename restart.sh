#!/usr/bin/env bash
# Restart the background tinyASR process.
# Usage: ./restart.sh [port] [host]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
"$ROOT/stop.sh"
if [ -n "${1:-}" ]; then
  "$ROOT/start.sh" "$@"
else
  "$ROOT/start.sh"
fi
