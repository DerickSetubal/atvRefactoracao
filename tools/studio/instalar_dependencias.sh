#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[[ -x .venv/bin/python ]] || python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
if [[ ! -f vendor/node_modules/three/build/three.module.js ]]; then
  npm install --prefix vendor --no-audit --no-fund --save-exact three@0.170.0
fi
chmod +x POLIGLOTA-STUDIO
# Double-click launch via desktop menu, no root and no dependency on cwd.
.venv/bin/python registrar_desktop.py
