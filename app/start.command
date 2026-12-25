#!/bin/sh
# Double-click to start Dayroll on macOS. Keep this window open while you use it.
cd "$(dirname "$0")" || exit 1
if [ ! -x ".venv/bin/python" ]; then
  echo "Dayroll isn't set up yet. In this folder run:"
  echo "  uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt"
  exit 1
fi
exec .venv/bin/python run.py
