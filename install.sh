#!/usr/bin/env bash
# One-shot installer for tinyASR (speech transcription + Persian OCR).
#
# It creates the Python virtualenv, installs dependencies, installs missing
# build tools automatically (uv, gcc/build-essential, Rust via rustup),
# builds the native tinyasr library, prepares the database, creates the
# default admin user (admin / admin123), downloads the default speech models
# and the Khatkhan OCR model.
#
# Usage:
#   ./install.sh                # install everything, no systemd service
#   ./install.sh --systemd      # also install & enable a systemd service
#                               # (auto-start after VPS reboot, needs root/sudo)
#   ./install.sh --no-models    # skip downloading speech models (install later
#                               # from the Settings page or with fetch_model)
#   ./install.sh --all-models   # download every speech model in the catalog
#   ./install.sh --port 8004    # port written to .env for the service
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

WITH_SYSTEMD=0
MODEL_MODE="default"   # default | none | all
PORT_OPT=""

usage() {
  sed -n '2,18p' "$0" | sed 's/^# \{0,1\}//'
}

while [ $# -gt 0 ]; do
  case "$1" in
    --systemd|--with-systemd) WITH_SYSTEMD=1 ;;
    --no-models) MODEL_MODE="none" ;;
    --all-models) MODEL_MODE="all" ;;
    --port) shift; PORT_OPT="${1:-}" ;;
    --port=*) PORT_OPT="${1#--port=}" ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
  shift
done

log() { echo; echo "==> $*"; }

# shellcheck source=scripts/prereqs.sh
. "$ROOT/scripts/prereqs.sh"

# ---------------------------------------------------------------------------
# 1) Prerequisites (Python, uv, a C linker and Rust are installed if missing)
# ---------------------------------------------------------------------------
if ! command -v python3 >/dev/null 2>&1; then
  echo ">> python3 not found; installing it..."
  pkg_install python3 python3-venv >/dev/null 2>&1 || pkg_install python3 || true
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo "ERROR: python3 is required (recommended: Python 3.12)." >&2
  exit 1
fi
log "Python: $(python3 --version)"

log "Checking build prerequisites (uv, C linker, Rust)"
ensure_uv || echo "WARNING: uv not available; falling back to python3 -m venv + pip."
if ! ensure_cc; then
  echo "ERROR: a C compiler (gcc) is required to build libtinyasr.so." >&2
  exit 1
fi
if ! ensure_rust; then
  echo "ERROR: Rust is required to build libtinyasr.so." >&2
  exit 1
fi
log "Rust: $(cargo --version 2>/dev/null || echo unknown)"

# ---------------------------------------------------------------------------
# 2) Virtualenv, dependencies, native library, database, OCR model
#    (delegated to scripts/setup.sh)
# ---------------------------------------------------------------------------
if [ -f "$ROOT/scripts/setup.sh" ]; then
  log "Running scripts/setup.sh"
  bash "$ROOT/scripts/setup.sh"
else
  echo "ERROR: scripts/setup.sh not found." >&2
  exit 1
fi

PY="$ROOT/.venv/bin/python"
if [ ! -x "$PY" ]; then
  echo "ERROR: virtualenv was not created at $ROOT/.venv" >&2
  exit 1
fi

# ---------------------------------------------------------------------------
# 3) Environment file (secret key, host/port, debug, allowed hosts)
#    The server's own IP/hostname are added automatically and "*" is allowed so
#    the site works whether it is opened by IP or by domain name. Without this
#    Django (DEBUG=0) answers "Bad Request (400)" / DisallowedHost.
# ---------------------------------------------------------------------------
detect_server_hosts() {
  local hosts="localhost,127.0.0.1,[::1],0.0.0.0"
  local ip
  for ip in $(hostname -I 2>/dev/null || true); do
    case "$ip" in
      127.*|"") continue ;;
    esac
    hosts="$hosts,$ip"
  done
  if command -v curl >/dev/null 2>&1; then
    ip="$(curl -fsS --max-time 3 https://api.ipify.org 2>/dev/null || true)"
    if [ -n "$ip" ]; then
      hosts="$hosts,$ip"
    fi
  fi
  local hn
  hn="$(hostname 2>/dev/null || true)"
  if [ -n "$hn" ]; then
    hosts="$hosts,$hn"
  fi
  # "*" makes every hostname/IP valid (useful for domains, proxies, changing IPs).
  hosts="$hosts,*"
  # de-duplicate while keeping order
  echo "$hosts" | tr ',' '\n' | awk '!seen[$0]++' | paste -sd, -
}

detect_csrf_origins() {
  local port="$1"
  local origins="http://localhost:$port,http://127.0.0.1:$port"
  local ip
  for ip in $(hostname -I 2>/dev/null || true); do
    case "$ip" in
      127.*|"") continue ;;
    esac
    origins="$origins,http://$ip:$port"
  done
  if command -v curl >/dev/null 2>&1; then
    ip="$(curl -fsS --max-time 3 https://api.ipify.org 2>/dev/null || true)"
    if [ -n "$ip" ]; then
      origins="$origins,http://$ip:$port"
    fi
  fi
  local hn
  hn="$(hostname 2>/dev/null || true)"
  if [ -n "$hn" ]; then
    origins="$origins,http://$hn:$port"
  fi
  echo "$origins" | tr ',' '\n' | awk '!seen[$0]++' | paste -sd, -
}

TARGET_PORT="${PORT_OPT:-8004}"
if [ -f "$ROOT/.env" ]; then
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  if [ -z "$PORT_OPT" ] && [ -n "${PORT:-}" ]; then
    TARGET_PORT="$PORT"
  fi
fi
ALLOWED_HOSTS_VALUE="$(detect_server_hosts)"
CSRF_ORIGINS_VALUE="$(detect_csrf_origins "$TARGET_PORT")"

if [ ! -f "$ROOT/.env" ]; then
  log "Creating .env"
  SECRET="$("$PY" - <<'PY'
import secrets
print(secrets.token_urlsafe(50))
PY
)"
  cat >"$ROOT/.env" <<EOF
# tinyASR environment configuration (generated by install.sh)
DJANGO_SECRET_KEY=$SECRET
DJANGO_DEBUG=0
DJANGO_ALLOWED_HOSTS=$ALLOWED_HOSTS_VALUE
DJANGO_CSRF_TRUSTED_ORIGINS=$CSRF_ORIGINS_VALUE
HOST=0.0.0.0
PORT=$TARGET_PORT
DJANGO_TIME_ZONE=Asia/Tehran
EOF
  echo "Created .env (allowed hosts: $ALLOWED_HOSTS_VALUE)."
else
  log "Updating .env (port and allowed hosts)"
  "$PY" - "$ROOT/.env" "$TARGET_PORT" "$ALLOWED_HOSTS_VALUE" "$CSRF_ORIGINS_VALUE" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
port, allowed, origins = sys.argv[2], sys.argv[3], sys.argv[4]
lines = path.read_text(encoding="utf-8").splitlines()
values = {"PORT": port}

def merge(existing: str, extra: str) -> str:
    items = [x.strip() for x in existing.split(",") if x.strip()]
    for x in extra.split(","):
        x = x.strip()
        if x and x not in items:
            items.append(x)
    return ",".join(items)

seen = set()
out = []
for line in lines:
    if line.startswith("#") or "=" not in line:
        out.append(line)
        continue
    key, _, val = line.partition("=")
    key = key.strip()
    if key == "PORT":
        val = port
    elif key == "DJANGO_ALLOWED_HOSTS":
        val = merge(val, allowed)
    elif key == "DJANGO_CSRF_TRUSTED_ORIGINS":
        val = origins
    out.append(f"{key}={val}")
    seen.add(key)
for key, val in (
    ("PORT", port),
    ("DJANGO_ALLOWED_HOSTS", allowed),
    ("DJANGO_CSRF_TRUSTED_ORIGINS", origins),
):
    if key not in seen:
        out.append(f"{key}={val}")
path.write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"Updated {path}")
PY
  echo "Updated .env (port: $TARGET_PORT, allowed hosts: $ALLOWED_HOSTS_VALUE)."
fi

# shellcheck disable=SC1091
set -a
. "$ROOT/.env"
set +a

# ---------------------------------------------------------------------------
# 4) Default admin user (admin / admin123) — also created by migration 0002,
#    this makes sure the account is an active superuser.
# ---------------------------------------------------------------------------
log "Ensuring default admin user (admin / admin123)"
"$PY" tinyasr_project/manage.py ensure_admin

# ---------------------------------------------------------------------------
# 5) Speech models
# ---------------------------------------------------------------------------
case "$MODEL_MODE" in
  none)
    log "Skipping speech model download (--no-models)"
    ;;
  all)
    log "Downloading all speech models (this can take a while)"
    "$PY" tinyasr_project/manage.py fetch_model --all || \
      echo "WARNING: some models could not be downloaded (network?). Retry later with: .venv/bin/python tinyasr_project/manage.py fetch_model --all"
    ;;
  *)
    log "Downloading default speech models (fa, en-fa, fr-de, en-ru-uk + base files)"
    "$PY" tinyasr_project/manage.py fetch_model fa en-fa fr-de en-ru-uk silero_vad tinylid tinypar || \
      echo "WARNING: some models could not be downloaded (network?). Retry later from the Settings page or with: .venv/bin/python tinyasr_project/manage.py fetch_model fa en-fa fr-de en-ru-uk silero_vad tinylid tinypar"
    ;;
esac

# ---------------------------------------------------------------------------
# 6) Optional systemd service (auto-start on boot)
# ---------------------------------------------------------------------------
if [ "$WITH_SYSTEMD" -eq 1 ]; then
  log "Installing systemd service"
  if ! command -v systemctl >/dev/null 2>&1; then
    echo "WARNING: systemctl not found on this machine; skipping systemd service."
    echo "         You can still start the app in the background with ./start.sh"
  else
    if [ "$(id -u)" -eq 0 ]; then
      SUDO=""
      SVC_USER="${SERVICE_USER:-${SUDO_USER:-root}}"
    elif command -v sudo >/dev/null 2>&1; then
      SUDO="sudo"
      SVC_USER="${SERVICE_USER:-$(id -un)}"
    else
      echo "ERROR: installing a systemd service needs root or sudo." >&2
      echo "       Re-run with sudo: sudo ./install.sh --systemd" >&2
      exit 1
    fi

    UNIT_FILE="$(mktemp)"
    cat >"$UNIT_FILE" <<EOF
[Unit]
Description=tinyASR speech transcription and OCR (Django)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$SVC_USER
WorkingDirectory=$ROOT
EnvironmentFile=-$ROOT/.env
ExecStart=/bin/bash "$ROOT/run.sh"
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
    $SUDO install -m 644 "$UNIT_FILE" /etc/systemd/system/tinyasr.service
    rm -f "$UNIT_FILE"
    $SUDO systemctl daemon-reload
    $SUDO systemctl enable tinyasr.service
    $SUDO systemctl restart tinyasr.service
    sleep 1
    $SUDO systemctl --no-pager --full status tinyasr.service | head -n 15 || true
    echo "systemd service installed; it will start automatically after reboot."
    echo "Manage it with: systemctl status|restart|stop tinyasr"
  fi
fi

# ---------------------------------------------------------------------------
# 7) Summary
# ---------------------------------------------------------------------------
HOST_SHOW="${HOST:-0.0.0.0}"
PORT_SHOW="${PORT:-8004}"
log "Installation complete"
cat <<EOF
  URL:      http://${HOST_SHOW}:${PORT_SHOW}/
  Login:    admin / admin123   (change this password after the first login!)
  Users:    create more users in the admin panel at /admin/
  Start:    ./start.sh          (background)
  Stop:     ./stop.sh
  Restart:  ./restart.sh
  Foreground: ./run.sh
EOF
if [ "$WITH_SYSTEMD" -ne 1 ]; then
  echo
  echo "Tip: to auto-start after a VPS reboot, re-run with systemd:"
  echo "  sudo ./install.sh --systemd"
fi
