#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ -f .venv/bin/activate ]]; then
    source .venv/bin/activate
fi
export PATH="$HOME/.elan/bin:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
if [[ ! -d studio/node_modules ]]; then
    echo 'Install frontend dependencies first: cd studio && npm install' >&2
    exit 1
fi
python -m uvicorn logos.api.app:app --host 127.0.0.1 --port 8000 &
api_pid=$!
trap 'kill "$api_pid" 2>/dev/null || true' EXIT
# Vite remains in the foreground; Ctrl-C terminates the local session.
cd studio
npm run dev
