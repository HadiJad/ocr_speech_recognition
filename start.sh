#!/usr/bin/env bash
# Start tinyASR in the background (PID file + log in data/run/).
# Usage: ./start.sh [port] [host]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

if [ -f "$ROOT/.env" ]; then
  set -a
  # shellcheck disable=SC1090
  . "$ROOT/.env"
  set +a
fi

HOST="${2:-${HOST:-0.0.0.0}}"
PORT="${1:-${PORT:-8000}}"

RUN_DIR="$ROOT/data/run"
mkdir -p "$RUN_DIR"
PID_FILE="$RUN_DIR/tinyasr.pid"
LOG_FILE="$RUN_DIR/tinyasr.log"

if [ -f "$PID_FILE" ]; then
  OLD_PID="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [ -n "$OLD_PID" ] && kill -0 "$OLD_PID" 2>/dev/null; then
    echo "tinyASR is already running (PID $OLD_PID). Use ./restart.sh or ./stop.sh."
    exit 0
  fi
  rm -f "$PID_FILE"
fi

if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "ERROR: .venv not found. Run ./install.sh first." >&2
  exit 1
fi

echo "Starting tinyASR on ${HOST}:${PORT}..."
nohup env HOST="$HOST" PORT="$PORT" "$ROOT/run.sh" "$PORT" >>"$LOG_FILE" 2>&1 &
NEW_PID=$!
echo "$NEW_PID" >"$PID_FILE"

# Wait briefly to make sure the server did not crash immediately.
for _ in $(seq 1 20); do
  if ! kill -0 "$NEW_PID" 2>/dev/null; then
    echo "ERROR: tinyASR failed to start. Last log lines:" >&2
    tail -n 20 "$LOG_FILE" >&2 || true
    rm -f "$PID_FILE"
    exit 1
  fi
  if "$ROOT/.venv/bin/python" - "$HOST" "$PORT" <<'PY' 2>/dev/null
import socket, sys
host, port = sys.argv[1], int(sys.argv[2])
host = "127.0.0.1" if host in ("0.0.0.0", "::", "[::]") else host
s = socket.socket()
s.settimeout(0.5)
try:
    s.connect((host, port))
except OSError:
    sys.exit(1)
finally:
    s.close()
PY
  then
    echo "tinyASR started (PID $NEW_PID)."
    echo "  URL:  http://${HOST}:${PORT}/"
    echo "  Log:  $LOG_FILE"
    exit 0
  fi
  sleep 0.5
done

echo "tinyASR process is running (PID $NEW_PID) but the port is not open yet. Check $LOG_FILE"
