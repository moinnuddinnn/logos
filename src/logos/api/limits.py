"""Limit ordinary API bodies before parsing; archive imports stream separately."""

from starlette.responses import JSONResponse

MAX_BODY = 2 * 1024 * 1024
IMPORT_PATH = '/api/workspace/projects/import'


class BodyLimit:

    def __init__(self, app, limit=MAX_BODY):
        self.app = app
        self.limit = limit

    async def __call__(self, scope, receive, send):

        if (
            scope['type'] != 'http'
            or not scope['path'].startswith('/api/')
            or scope['method'] not in {'POST', 'PUT', 'PATCH', 'DELETE'}
            or scope['path'].rstrip('/') == IMPORT_PATH
        ):
            await self.app(scope, receive, send)
            return

        payload = bytearray()

        while True:

            event = await receive()

            if event['type'] == 'http.disconnect':
                return

            chunk = event.get('body', b'')

            if len(payload) + len(chunk) > self.limit:

                response = JSONResponse(
                    {'detail': 'Request body too large'},
                    status_code=413
                )

                await response(scope, receive, send)
                return

            payload.extend(chunk)

            if not event.get('more_body', False):
                break

        sent = False

        async def replay():

            nonlocal sent

            if not sent:
                sent = True

                return {
                    'type': 'http.request',
                    'body': bytes(payload),
                    'more_body': False
                }

            return await receive()

        await self.app(scope, replay, send)
