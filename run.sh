#!/usr/bin/env bash
# Start the tinyASR Django web app in the foreground.
# Usage: ./run.sh [port]        (default port 8004, host 127.0.0.1)
#        HOST=0.0.0.0 ./run.sh 8004
# Optional .env file in the project root is loaded automatically.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ROOT/.env"
  set +a
fi

PORT="${1:-${PORT:-8004}}"
HOST="${HOST:-127.0.0.1}"
PY="$ROOT/.venv/bin/python"

if [ ! -x "$PY" ]; then
  echo "ERROR: virtualenv not found at $ROOT/.venv (run ./install.sh or scripts/setup.sh first)." >&2
  exit 1
fi

if [ ! -f "$ROOT/upstream/target/release/libtinyasr.so" ]; then
  echo "Native library missing; building it first..."
  "$ROOT/scripts/build_lib.sh"
fi

export PYTHONUNBUFFERED=1
# --insecure lets Django serve static files even when DJANGO_DEBUG=0.
exec "$PY" tinyasr_project/manage.py runserver "${HOST}:${PORT}" --noreload --insecure
