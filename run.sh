#!/usr/bin/env bash
# One-command setup + run (macOS/Linux).
#   ./run.sh        real local model (Hugging Face Qwen2.5-0.5B), falls back to mock if torch can't install
#   ./run.sh mock   offline stand-in model only
set -e
cd "$(dirname "$0")"
# torch needs Python 3.10-3.13: pick the newest of those available
if [ -z "$PYTHON" ]; then
  for v in 3.13 3.12 3.11 3.10; do command -v python$v >/dev/null && PYTHON=python$v && break; done
  PYTHON=${PYTHON:-python3}
fi
echo "Using $($PYTHON --version)"
if [ ! -d .venv ]; then echo "Creating .venv ..."; $PYTHON -m venv .venv; fi
source .venv/bin/activate
pip install -q --upgrade pip
echo "Installing core dependencies..."
pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
if [ "$1" = "mock" ]; then
  export LLM_PROVIDER=mock
else
  echo "Installing local LLM libraries (torch, transformers)... first time takes a few minutes"
  if ! pip install -q -r requirements-llm.txt; then
    echo "!! Could not install torch for $(python --version). Falling back to mock provider."
    echo "!! Install Python 3.12 (brew install python@3.12), delete .venv and re-run for the real model."
    export LLM_PROVIDER=mock
  fi
fi
echo "Running tests..."
LLM_PROVIDER=mock python -m pytest -q
echo
echo "Server → http://127.0.0.1:8000   (Swagger: /docs)"
echo "First real-model start downloads ~1 GB; header shows 'loading model…' until ready."
( sleep 4; command -v open >/dev/null && open http://127.0.0.1:8000 ) &
exec uvicorn app.main:app --host 127.0.0.1 --port 8000
