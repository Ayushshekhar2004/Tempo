#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")"
if [[ $(uname -sm) != "Linux x86_64" || $EUID == 0 ]]; then
  echo "Launch as your regular user on Linux x86_64." >&2
  exit 1
fi
if ! command -v npm >/dev/null || ! node -e '
  const [major, minor] = process.versions.node.split(".").map(Number);
  process.exit(major > 22 || major === 22 && minor >= 12 || major === 20 && minor >= 19 ? 0 : 1);
'; then
  echo "Install Node.js 24 with npm, then rerun this script." >&2
  exit 1
fi
export TEMPO_HOME="${TEMPO_HOME:-$HOME/.local/share/tempo-8b-preview}"
mkdir -p "$TEMPO_HOME"
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv || { echo "Install python3-venv and retry." >&2; exit 1; }
fi
if ! cmp -s backend/requirements.txt .venv/tempo-requirements.txt; then
  .venv/bin/python -m pip install -r backend/requirements.txt
  cp backend/requirements.txt .venv/tempo-requirements.txt
fi
if [[ ! -x frontend/node_modules/.bin/vite ]] ||
   ! cmp -s frontend/package-lock.json frontend/node_modules/.tempo-lock; then
  npm --prefix frontend ci
  cp frontend/package-lock.json frontend/node_modules/.tempo-lock
fi
if [[ ! -f frontend/dist/index.html ]] ||
   [[ -n $(find frontend/src frontend/public frontend/index.html frontend/vite.config.ts frontend/tsconfig.json frontend/node_modules/.tempo-lock -newer frontend/dist/index.html -print -quit) ]]; then
  npm --prefix frontend run build
fi
if [[ ${1:-} == --build-only ]]; then exit 0; fi
exec .venv/bin/python run.py
