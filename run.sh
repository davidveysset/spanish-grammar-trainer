#!/usr/bin/env bash
# Launch the Spanish Grammar Trainer locally.
# Creates a virtualenv + installs deps on first run, then starts Streamlit.
# The Network URL it prints is the one to open on your phone (same Wi-Fi).
set -euo pipefail
cd "$(dirname "$0")"

VENV=".venv"
if [ ! -d "$VENV" ]; then
  echo "Creating virtual environment…"
  python3 -m venv "$VENV"
  "$VENV/bin/python" -m pip install --upgrade pip
  "$VENV/bin/python" -m pip install -r requirements.txt
fi

exec "$VENV/bin/streamlit" run app.py
