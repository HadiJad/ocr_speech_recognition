#!/usr/bin/env bash
# Shared prerequisite helpers for tinyASR scripts (sourced, never executed).
# Installs missing build tools user-locally or via the system package manager
# when possible: curl/wget, uv, Rust (rustup, no sudo needed) and a C linker.

export PATH="$HOME/.cargo/bin:$HOME/.local/bin:$PATH"

_as_root() {
  if [ "$(id -u)" -eq 0 ]; then
    "$@"
  elif command -v sudo >/dev/null 2>&1; then
    sudo "$@"
  else
    return 1
  fi
}

pkg_install() {
  if command -v apt-get >/dev/null 2>&1; then
    _as_root env DEBIAN_FRONTEND=noninteractive apt-get update -y >/dev/null 2>&1 || true
    _as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y "$@"
  elif command -v dnf >/dev/null 2>&1; then
    _as_root dnf install -y "$@"
  elif command -v yum >/dev/null 2>&1; then
    _as_root yum install -y "$@"
  elif command -v apk >/dev/null 2>&1; then
    _as_root apk add --no-cache "$@"
  else
    return 1
  fi
}

_fetch() {
  # Print a URL to stdout using curl or wget.
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "$1"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "$1"
  else
    return 1
  fi
}

ensure_download_tools() {
  if command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1; then
    return 0
  fi
  echo ">> Neither curl nor wget found; installing curl..."
  pkg_install curl ca-certificates >/dev/null 2>&1 || pkg_install curl || true
  command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1
}

ensure_uv() {
  # uv is optional: setup.sh falls back to python3 -m venv + pip.
  if command -v uv >/dev/null 2>&1; then
    return 0
  fi
  echo ">> uv not found; installing uv into $HOME/.local/bin..."
  ensure_download_tools || return 1
  if command -v curl >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$HOME/.local/bin" sh >/dev/null 2>&1 || return 1
  else
    wget -qO- https://astral.sh/uv/install.sh | env UV_INSTALL_DIR="$HOME/.local/bin" sh >/dev/null 2>&1 || return 1
  fi
  export PATH="$HOME/.local/bin:$PATH"
  hash -r
  command -v uv >/dev/null 2>&1
}

ensure_rust() {
  if command -v cargo >/dev/null 2>&1 && command -v rustc >/dev/null 2>&1; then
    return 0
  fi
  echo ">> Rust toolchain not found; installing it with rustup (user-local in $HOME/.cargo, no sudo)..."
  ensure_download_tools || {
    echo "ERROR: need curl or wget to download rustup." >&2
    return 1
  }
  local rc=0
  if command -v curl >/dev/null 2>&1; then
    curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs \
      | sh -s -- -y --profile minimal --default-toolchain stable --no-modify-path || rc=$?
  else
    wget -qO- https://sh.rustup.rs \
      | sh -s -- -y --profile minimal --default-toolchain stable --no-modify-path || rc=$?
  fi
  export PATH="$HOME/.cargo/bin:$PATH"
  hash -r
  if [ "$rc" -ne 0 ] || ! command -v cargo >/dev/null 2>&1; then
    echo "ERROR: rustup failed to install Rust. Install it manually (https://rustup.rs) and re-run." >&2
    return 1
  fi
  echo ">> Rust installed: $(cargo --version), $(rustc --version)"
}

ensure_cc() {
  # A C linker is needed by cargo to link libtinyasr.so.
  if command -v cc >/dev/null 2>&1 || command -v gcc >/dev/null 2>&1; then
    return 0
  fi
  if [ -x "$HOME/.local/bin/zigcc" ]; then
    export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER="$HOME/.local/bin/zigcc"
    return 0
  fi
  echo ">> No C compiler/linker (cc/gcc) found; installing it..."
  pkg_install build-essential >/dev/null 2>&1 || pkg_install gcc >/dev/null 2>&1 || pkg_install gcc musl-dev >/dev/null 2>&1 || true
  hash -r
  if command -v cc >/dev/null 2>&1 || command -v gcc >/dev/null 2>&1; then
    return 0
  fi
  echo "ERROR: no C linker found. Install gcc/build-essential (e.g. 'sudo apt-get install -y build-essential') and re-run." >&2
  return 1
}
