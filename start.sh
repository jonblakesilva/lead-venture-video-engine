#!/usr/bin/env bash
# One step: installs what is missing, checks the computer, opens the app. Safe to run every time.
set -u
cd "$(dirname "$0")"
say() { printf '\n== %s\n' "$1"; }
have() { command -v "$1" >/dev/null 2>&1; }
stop() { printf '\n%s\n\n' "$1"; [ -t 0 ] && read -r -p "Press Enter to close." _; exit 1; }

PY=""
for c in python3.13 python3.12 python3.11 python3 python; do
  if have "$c" && "$c" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 11) else 1)' 2>/dev/null; then PY="$c"; break; fi
done

if [ "$(uname)" = "Darwin" ] && have brew; then
  [ -z "$PY" ] && { say "Installing Python"; brew install python@3.12 && PY=python3.12; }
  have node || { say "Installing Node.js"; brew install node; }
  have ffmpeg || { say "Installing FFmpeg"; brew install ffmpeg; }
fi

[ -z "$PY" ] && stop "Python 3.11 or later is needed. Get it from https://www.python.org/downloads/ then open this file again."
have node || stop "Node.js 22 or later is needed. Get it from https://nodejs.org then open this file again."
node -e 'process.exit(+process.versions.node.split(".")[0] >= 22 ? 0 : 1)' || stop "Node.js is too old. Install version 22 or later from https://nodejs.org then open this file again."
have ffmpeg || stop "FFmpeg is needed. Mac: install Homebrew from https://brew.sh then open this file again. Linux: sudo apt install ffmpeg"

if [ ! -x .venv/bin/python ]; then
  say "Setting up a private Python space for this project (first time only)"
  "$PY" -m venv .venv || stop "Could not set up Python. On Linux try: sudo apt install python3-venv"
fi
VPY=.venv/bin/python

stamp=".venv/.installed"
if [ ! -f "$stamp" ] || [ requirements.txt -nt "$stamp" ] || [ requirements-media.txt -nt "$stamp" ]; then
  say "Installing the Python parts (a few minutes the first time)"
  "$VPY" -m pip install --quiet --upgrade pip
  "$VPY" -m pip install --quiet -r requirements.txt || stop "The Python install failed. Check your internet and open this file again."
  "$VPY" -m pip install --quiet -r requirements-media.txt keyring || echo "Photo extras did not install. Videos still work; photo cards and face tracking will be skipped."
  touch "$stamp"
fi

if [ ! -d node_modules/remotion ] || [ package-lock.json -nt node_modules/.package-lock.json ]; then
  say "Installing the video parts (a few minutes the first time)"
  npm install --no-fund --no-audit || stop "The video parts failed to install. Check your internet and open this file again."
fi

say "Checking this computer"
"$VPY" scripts/doctor.py || stop "Fix the lines marked FIX above, then open this file again."

say "Opening the app. Leave this window open while you work. Close it to stop."
exec "$VPY" scripts/app.py --open "$@"
