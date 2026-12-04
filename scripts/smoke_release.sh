#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
    echo "Usage: smoke_release.sh path/to/package.whl" >&2
    exit 2
fi

WHEEL="$(realpath "$1")"
test -f "$WHEEL"

TEMP="$(mktemp -d /tmp/logos-install-XXXXXX)"
trap 'rm -rf "$TEMP"' EXIT

unset PYTHONPATH PYTHONHOME
unset LOGOS_WORKSPACE_URL

export LOGOS_WORKSPACE_DB="$TEMP/test.sqlite3"
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
export MKL_NUM_THREADS=1

echo "===== CREATING CLEAN INSTALLATION ====="

python -m venv "$TEMP/venv"

PYTHON="$TEMP/venv/bin/python"

"$PYTHON" -m pip install \
    "${WHEEL}[studio,ann]"

"$PYTHON" -m pip check

cd "$TEMP"

echo "===== VERIFYING INSTALLED PACKAGE ====="

"$PYTHON" -I - <<'PY'
import sys
from pathlib import Path

import logos

from fastapi.testclient import TestClient

from logos.api.production import create_app, default_dist

package = Path(logos.__file__).resolve()

assert package.is_relative_to(
    Path(sys.prefix).resolve()
)

print("Installed version:", logos.__version__)
print("Package location:", package)

root = default_dist()

assert (root / 'index.html').is_file()

javascript = next(
    (root / 'assets').glob('*.js')
)

with TestClient(create_app()) as client:

    assert client.get('/').status_code == 200

    assert client.get(
        '/assets/' + javascript.name
    ).status_code == 200

    assert client.post(
        '/api/validate',
        json={'goal': 'P -> P'}
    ).json() == {'valid': True}

    response = client.post(
        '/api/workspace/projects',
        json={'name': 'Installation smoke test'}
    )

    assert response.status_code == 201, response.text

print("Bundled Studio: PASS")
print("Mathematical API: PASS")
print("Installed database migrations: PASS")
PY

"$PYTHON" -m logos doctor --core-only

"$TEMP/venv/bin/logos-studio" --help

echo "===== PACKAGE VERIFICATION PASSED ====="
