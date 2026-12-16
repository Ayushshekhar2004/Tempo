#!/bin/zsh
set -e
cd "$(dirname "$0")"
python3 -m venv .build/pack
.build/pack/bin/python -m pip install --upgrade pip==26.3
.build/pack/bin/python -m pip install -r desktop/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
.build/pack/bin/python desktop/build.py
if [[ -e Tempo.app ]]; then
  echo "Your existing application was preserved. New build in .build/release/Tempo.app."
else
  ditto .build/release/Tempo.app Tempo.app
fi
