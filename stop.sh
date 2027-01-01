#!/usr/bin/env bash
# Stop the background tinyASR process started by start.sh.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RUN_DIR="$ROOT/data/run"
PID_FILE="$RUN_DIR/tinyasr.pid"

if [ ! -f "$PID_FILE" ]; then
  echo "tinyASR is not running (no PID file)."
  exit 0
fi

PID="$(cat "$PID_FILE" 2>/dev/null || true)"
if [ -z "$PID" ] || ! kill -0 "$PID" 2>/dev/null; then
  echo "tinyASR is not running (stale PID file removed)."
  rm -f "$PID_FILE"
  exit 0
fi

echo "Stopping tinyASR (PID $PID)..."
kill "$PID" 2>/dev/null || true
for _ in $(seq 1 20); do
  if ! kill -0 "$PID" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Stopped."
    exit 0
  fi
  sleep 0.5
done

echo "Process did not exit in time; forcing stop."
kill -9 "$PID" 2>/dev/null || true
rm -f "$PID_FILE"
echo "Stopped."
