"""Local production server for the compiled LOGOS Studio."""

import argparse
import os
from pathlib import Path

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.responses import FileResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from logos.api.app import app as api_app


def default_dist():

    packaged = (
        Path(__file__).resolve().parents[1]
        / 'studio_dist'
    )

    if packaged.is_dir():
        return packaged

    return Path.cwd() / 'studio' / 'dist'


def create_app(dist=None):

    root = Path(
        dist if dist is not None else default_dist()
    ).resolve()

    index = root / 'index.html'
    assets = root / 'assets'

    if not index.is_file() or not assets.is_dir():
        raise FileNotFoundError(
            'Compiled Studio unavailable. Run npm run build in studio.'
        )

    async def homepage(_request):

        return FileResponse(
            index,
            media_type='text/html',
            headers={'Cache-Control': 'no-store'}
        )

    return Starlette(
        routes=[
            Route('/', homepage),
            Mount(
                '/assets',
                app=StaticFiles(
                    directory=assets,
                    follow_symlink=False
                )
            ),
            Mount('/', app=api_app)
        ],
        middleware=[
            Middleware(
                TrustedHostMiddleware,
                allowed_hosts=[
                    '127.0.0.1',
                    'localhost',
                    'testserver'
                ]
            )
        ]
    )


def main(argv=None):

    parser = argparse.ArgumentParser(
        description='Run the production LOGOS Studio'
    )

    parser.add_argument(
        '--port',
        type=int,
        default=8765
    )

    parser.add_argument(
        '--dist',
        type=Path,
        help='Compiled frontend directory'
    )

    args = parser.parse_args(argv)

    if not 1 <= args.port <= 65535:
        parser.error('Port must be between 1 and 65535')

    try:
        application = create_app(args.dist)

    except FileNotFoundError as exc:
        parser.error(str(exc))

    os.environ['LOGOS_STUDIO_PORT'] = str(args.port)

    import uvicorn

    uvicorn.run(
        application,
        host='127.0.0.1',
        port=args.port,
        proxy_headers=False
    )

    return 0


if __name__ == '__main__':
    raise SystemExit(main())
