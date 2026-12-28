#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ ! -f .env ]]; then cp .env.example .env; fi
if [[ ! -x .venv/bin/python ]]; then
  PYTHON=""
  for candidate in python3.13 python3.12 python3; do
    if command -v "$candidate" >/dev/null && "$candidate" -c 'import sys; assert sys.version_info >= (3,12)' 2>/dev/null; then PYTHON="$candidate"; break; fi
  done
  if [[ -z "$PYTHON" ]]; then echo "Install Python 3.12 or 3.13 first."; exit 1; fi
  "$PYTHON" -m venv .venv
fi
.venv/bin/python -m pip install -r requirements.txt
if grep -Eq '^MODEL_MODE=(live|ollama)[[:space:]]*$' .env; then .venv/bin/python -m pip install -r requirements-live.txt; fi
if grep -Eq '^MODEL_MODE=ollama[[:space:]]*$' .env; then
  .venv/bin/python -m app.ollama_check --probe
fi
echo "Evidence Compiler: http://127.0.0.1:${PORT:-8001}"
exec .venv/bin/python -m uvicorn app.api:app --host 127.0.0.1 --port "${PORT:-8001}"
