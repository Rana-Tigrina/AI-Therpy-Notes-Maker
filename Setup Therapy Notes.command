#!/bin/bash
set -eu
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
echo 'One-time setup downloads the Python packages, local speech and note models and llama.cpp.'
if command -v uv >/dev/null; then
  if [ ! -x .venv/bin/python ]; then uv venv --python 3.12 .venv; fi
  uv pip install --python .venv/bin/python -r requirements-local.txt
elif command -v python3.12 >/dev/null; then
  python3.12 -m venv .venv
  .venv/bin/python -m pip install -r requirements-local.txt
else
  echo 'Install Python 3.12 from python.org or install uv, then run Setup again.'
  exit 1
fi
.venv/bin/python prepare.py
