#!/bin/bash
set -eu
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo 'Please complete the one-time setup in README.md first.'
  exit 1
fi
exec .venv/bin/python app.py --open
