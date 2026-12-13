#!/usr/bin/env bash
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y python3 python3-venv python3-pip ca-certificates libstdc++6 libgomp1
cd /root/litertlm-mobile
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
# Fail installation if native runtime loading fails, rather than announcing success.
.venv/bin/python -c 'import litert_lm; print("LiteRT-LM runtime import OK")'
.venv/bin/litert-lm --version
.venv/bin/python server.py --show-key >/dev/null
