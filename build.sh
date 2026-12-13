#!/bin/sh
set -eu
cd "$(dirname "$0")"
command -v uv >/dev/null || { echo 'Install uv: https://docs.astral.sh/uv/'; exit 1; }
[ -x .venv/bin/python ] || uv venv .venv --python python3
uv pip install --python .venv/bin/python -r requirements-build.txt
exec .venv/bin/python tools/build.py
