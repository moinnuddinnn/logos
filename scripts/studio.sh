#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
if [[ -f .venv/bin/activate ]]; then
    source .venv/bin/activate
fi
export PATH="$HOME/.elan/bin:$PATH"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
if [[ ! -f studio/node_modules/vite/bin/vite.js ]]; then
    echo 'Install frontend dependencies first: cd studio && npm install' >&2
    exit 1
fi
# Never terminate an unrelated process occupying a port.
LOGOS_API_PORT=$(python - <<'PY'
import socket
import sys

with socket.socket() as frontend:
    try:
        frontend.bind(('127.0.0.1', 5173))
    except OSError:
        sys.exit('Port 5173 is busy. Stop your previous Studio frontend and retry.')
with socket.socket() as backend:
    try:
        backend.bind(('127.0.0.1', 8000))
    except OSError:
        backend.bind(('127.0.0.1', 0))
    print(backend.getsockname()[1])
PY
)
export LOGOS_API_PORT
api_pid=''
ui_pid=''
cleanup() {
    for pid in "$ui_pid" "$api_pid"; do
        if [[ -n "$pid" ]]; then
            kill "$pid" 2>/dev/null || true
        fi
    done
    for pid in "$ui_pid" "$api_pid"; do
        if [[ -n "$pid" ]]; then
            wait "$pid" 2>/dev/null || true
        fi
    done
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
printf 'LOGOS API: http://127.0.0.1:%s\n' "$LOGOS_API_PORT"
python -m uvicorn logos.api.app:app --host 127.0.0.1 --port "$LOGOS_API_PORT" &
api_pid=$!
# Check the actual validation route, not merely whether a port responds.
python - "$LOGOS_API_PORT" "$api_pid" <<'PY'
import json
import os
import sys
import time
import urllib.error
import urllib.request

port, pid = map(int, sys.argv[1:])
url = f'http://127.0.0.1:{port}/api/validate'
request = urllib.request.Request(
    url, data=b'{"goal":"P -> P"}', headers={'Content-Type': 'application/json'}
)
for _ in range(60):
    try:
        os.kill(pid, 0)
    except OSError:
        sys.exit('LOGOS API stopped before startup. See the server error above.')
    try:
        with urllib.request.urlopen(request, timeout=1) as response:
            if json.load(response).get('valid') is True:
                break
    except (OSError, ValueError):
        pass
    time.sleep(0.25)
else:
    sys.exit('LOGOS API did not become ready. Check the server logs above.')
PY
kill -0 "$api_pid"
echo 'API ready. Starting Studio: http://127.0.0.1:5173/'
# Launch Vite directly so cleanup terminates the actual server, not an npm wrapper.
(cd studio && exec node node_modules/vite/bin/vite.js) &
ui_pid=$!
# If either process exits, stop the other rather than leaving an orphan server.
wait -n "$api_pid" "$ui_pid"
