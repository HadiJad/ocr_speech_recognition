#!/usr/bin/env bash
# One-time local setup: Python virtualenv + Django, native tinyasr library, database,
# and decompression of any models in upstream/models/*.gz.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
# shellcheck source=prereqs.sh
. "$ROOT/scripts/prereqs.sh"

# 0) Build prerequisites: uv (optional), C linker and Rust (auto-installed) ---
ensure_uv || echo "WARNING: uv not available; falling back to python3 -m venv + pip."
ensure_cc || true
ensure_rust || true

# 1) Python virtualenv -------------------------------------------------------
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo ">> Creating Python virtualenv..."
  if command -v uv >/dev/null 2>&1; then
    uv venv --python 3.12 "$ROOT/.venv" || uv venv --python python3 "$ROOT/.venv"
  else
    if ! python3 -m venv "$ROOT/.venv" 2>/dev/null; then
      echo ">> python3 -m venv failed; trying to install python3-venv..."
      pkg_install python3-venv >/dev/null 2>&1 || true
      python3 -m venv "$ROOT/.venv"
    fi
  fi
fi

if command -v uv >/dev/null 2>&1; then
  uv pip install --python "$ROOT/.venv/bin/python" -r "$ROOT/requirements.txt"
else
  "$ROOT/.venv/bin/python" -m pip install -r "$ROOT/requirements.txt"
fi

# 1b) Khatkhan OCR engine (vendored in khatkhan/, CPU ONNX Runtime) -----------
if [ -f "$ROOT/khatkhan/pyproject.toml" ]; then
  echo ">> Installing Khatkhan OCR package..."
  if command -v uv >/dev/null 2>&1; then
    uv pip install --python "$ROOT/.venv/bin/python" "$ROOT/khatkhan[convert]"
  else
    "$ROOT/.venv/bin/python" -m pip install "$ROOT/khatkhan[convert]"
  fi
fi

# 2) Native library ----------------------------------------------------------
if [ ! -f "$ROOT/upstream/target/release/libtinyasr.so" ]; then
  echo ">> Building native tinyasr library..."
  "$ROOT/scripts/build_lib.sh"
fi

# 3) Database ----------------------------------------------------------------
"$ROOT/.venv/bin/python" tinyasr_project/manage.py migrate --noinput
"$ROOT/.venv/bin/python" tinyasr_project/manage.py ensure_admin || true

# 4) Models ------------------------------------------------------------------
if [ -d "$ROOT/upstream/models" ]; then
  "$ROOT/.venv/bin/python" tinyasr_project/manage.py prepare_models
fi

# 5) Khatkhan OCR model ------------------------------------------------------
if [ -f "$ROOT/khatkhan/pyproject.toml" ]; then
  echo ">> Preparing Khatkhan OCR model (models/khatkhan)..."
  "$ROOT/.venv/bin/python" tinyasr_project/manage.py fetch_khatkhan || \
    echo "WARNING: Khatkhan OCR model was not installed (offline?). Speech-to-text still works; retry later with: .venv/bin/python tinyasr_project/manage.py fetch_khatkhan"
fi

echo
echo "Setup complete. Start the app with:  ./start.sh  (background)  or  ./run.sh  (foreground)"
