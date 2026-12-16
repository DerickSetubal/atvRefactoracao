#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
PYTHON="${PYTHON:-.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then echo 'Instale a venv ou indique PYTHON=/caminho/python3' >&2; exit 1; fi
if [[ $# -gt 0 ]]; then export STUDIO_TEST_PROJECT="$1"; fi
"$PYTHON" -m compileall -q core ui baker tests studio.py
QT_QPA_PLATFORM=offscreen "$PYTHON" -m unittest discover -s tests -v
if command -v node >/dev/null; then
  node --check baker/baker.mjs
  node --check baker/repair.mjs
  node tests/repair_test.mjs
else echo 'WARNING Node ausente: teste do reparo JS não executado'; fi
