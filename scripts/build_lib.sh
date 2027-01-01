#!/usr/bin/env bash
# Build the native tinyasr library (libtinyasr.so + libtinyasr.a) from upstream/.
# The Django app loads upstream/target/release/libtinyasr.so through ctypes.
# Missing Rust (rustup) and a C compiler (gcc/build-essential) are installed
# automatically when possible.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# shellcheck source=prereqs.sh
. "$ROOT/scripts/prereqs.sh"

ensure_cc
ensure_rust

cd "$ROOT/upstream"

# The upstream crate builds rlib + staticlib; we also need a shared library (cdylib) for ctypes.
if ! grep -q '"cdylib"' Cargo.toml; then
  python3 - "$ROOT/upstream/Cargo.toml" <<'PY'
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
s = s.replace('crate-type = ["rlib", "staticlib"]', 'crate-type = ["rlib", "staticlib", "cdylib"]')
open(p, "w", encoding="utf-8").write(s)
print("patched Cargo.toml: added cdylib crate type")
PY
fi

# Pick a C linker for the cdylib link step: system cc/gcc, else the zig wrapper installed in ~/.local/bin.
if command -v cc >/dev/null 2>&1 || command -v gcc >/dev/null 2>&1; then
  echo "Using system C linker"
elif [ -x "$HOME/.local/bin/zigcc" ]; then
  export CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER="$HOME/.local/bin/zigcc"
  echo "Using zig cc linker ($HOME/.local/bin/zigcc)"
else
  echo "ERROR: no C linker found (need cc, gcc or zig)." >&2
  exit 1
fi

cargo build --release --features c-api "$@"

echo
echo "Built:"
ls -lh target/release/libtinyasr.so target/release/libtinyasr.a
