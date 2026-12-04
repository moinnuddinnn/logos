#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [[ -f .venv/bin/activate ]]; then
    source .venv/bin/activate
fi

if [[ -n "$(git status --porcelain)" ]]; then
    echo "Commit all source changes before building." >&2
    exit 1
fi

if [[ $# -gt 1 ]]; then
    echo "Usage: build_release.sh [output-directory]" >&2
    exit 2
fi

if [[ $# -eq 1 ]]; then
    mkdir -p "$1"
    OUTPUT="$(realpath "$1")"
else
    OUTPUT="$(mktemp -d /tmp/logos-release-XXXXXX)"
fi

if [[ -n "$(ls -A "$OUTPUT")" ]]; then
    echo "Output directory must be empty." >&2
    exit 1
fi

STAGE="$(mktemp -d /tmp/logos-build-XXXXXX)"

trap 'rm -rf "$STAGE"' EXIT

echo "===== BUILDING FRONTEND ====="

(
    cd studio
    npm ci
    npm run build
)

test -f studio/dist/index.html
test -d studio/dist/assets

echo "===== STAGING COMMITTED SOURCE ====="

git archive HEAD |
    tar -xf - -C "$STAGE"

mkdir -p "$STAGE/src/logos/studio_dist"

cp -a studio/dist/. \
    "$STAGE/src/logos/studio_dist/"

echo "===== BUILDING PYTHON DISTRIBUTIONS ====="

python -m build \
    --outdir "$OUTPUT" \
    "$STAGE"

echo "===== RELEASE ARTIFACTS ====="

ls -lh "$OUTPUT"

echo "Output directory: $OUTPUT"
