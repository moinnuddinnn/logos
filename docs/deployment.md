# LOGOS Production Deployment

## Development Mode

    bash scripts/studio.sh

Development mode runs FastAPI and the Vite development
server.

## Production Mode

Build the frontend:

    cd studio
    npm ci
    npm run build
    cd ..

Start the production server:

    logos-studio --port 8765

The production application serves compiled frontend
assets and the mathematical API from one local server.

## Security Boundary

Production Studio binds exclusively to 127.0.0.1.

Existing API origin validation remains active.

Only compiled frontend assets are exposed through the
static file handler.

This is a local research application, not an authenticated
multi-user internet service.

## Package Distribution

Install the build utility:

    python -m pip install build

Build distributions from committed source:

    bash scripts/build_release.sh

The build utility creates a wheel and source distribution
in an isolated staging directory.

The resulting packages include compiled Studio assets.

Ordinary Python builds without the release utility may
omit the compiled frontend.

## Installation Verification

    bash scripts/smoke_release.sh path/to/package.whl

Verification uses a fresh virtual environment and a
temporary SQLite database.

Personal workspace databases are not modified.

## External Research Resources

Lean, Lake, Mathlib, trained ANN and RL checkpoints,
and theorem indexes are not bundled in the wheel.

These remain separately managed research resources.

Run from the LOGOS research checkout when using resources
that depend on repository-relative paths.

## Production Diagnostics

While the production application is running:

    logos doctor --core-only --api-port 8765

## Mathematical Verification

Production deployment does not modify mathematical
inference rules or independent verification kernels.
