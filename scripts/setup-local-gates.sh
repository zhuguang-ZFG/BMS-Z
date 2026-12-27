#!/usr/bin/env bash
# Install the two external runtimes required by scripts/local-gates.sh.
# The CI workflow pins the same Playwright browser and whiteboard-engine commit.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PIN="696a7243c0e6ffb6827676e539c2ca5ebae2bf6b"
ENGINE_URL="https://github.com/geeklee/srt-whiteboard-animation.git"
ENGINE="$ROOT/tmp/srt-whiteboard-animation"

PY=""
for candidate in python3 python; do
  if command -v "$candidate" >/dev/null 2>&1 && "$candidate" -c 'import sys' >/dev/null 2>&1; then
    PY="$candidate"
    break
  fi
done
if [ -z "$PY" ]; then
  printf 'python3/python is required\n' >&2
  exit 1
fi

if ! "$PY" -c 'import playwright' >/dev/null 2>&1; then
  printf 'Playwright is not installed. Run:\n  %s -m pip install -r analog/analog-book/requirements.txt\n' "$PY" >&2
  exit 1
fi
"$PY" -m playwright install chromium

command -v git >/dev/null 2>&1 || {
  printf 'git is required to fetch the pinned whiteboard engine\n' >&2
  exit 1
}
mkdir -p "$ROOT/tmp"
if [ ! -d "$ENGINE/.git" ]; then
  git init "$ENGINE"
fi
current="$(git -C "$ENGINE" rev-parse HEAD 2>/dev/null || true)"
if [ "$current" != "$PIN" ]; then
  git -C "$ENGINE" fetch --depth=1 "$ENGINE_URL" "$PIN"
  git -C "$ENGINE" checkout --detach FETCH_HEAD
fi
test "$(git -C "$ENGINE" rev-parse HEAD)" = "$PIN"
printf 'local gate dependencies ready: Playwright Chromium + %s\n' "$PIN"
