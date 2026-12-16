"""Apply gzip to the actual serialized RobotState response. Never alter a sensor value."""
import gzip
import hashlib


class LoadEncoding:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if (scope["type"] != "http" or scope["method"] != "GET"
                or not scope["path"].endswith("/state") or "/robots/" not in scope["path"]
                or dict(scope["headers"]).get(b"x-embodied-load-state") != b"1"
                or dict(scope["headers"]).get(b"accept-encoding") != b"gzip"):
            return await self.app(scope, receive, send)
        start = None

        async def encode(message):
            nonlocal start
            if message["type"] == "http.response.start":
                if message["status"] == 200 and b"content-encoding" not in dict(message["headers"]):
                    start = message
                    return
            elif start is not None:
                if message["type"] != "http.response.body" or message.get("more_body"):
                    await send(start)
                    start = None
                else:
                    raw = message["body"]
                    wire = gzip.compress(raw, compresslevel=1, mtime=0)
                    headers = [(k,v) for k,v in start["headers"] if k not in (b"content-length", b"cache-control")]
                    headers.extend([(b"content-encoding", b"gzip"), (b"cache-control", b"no-store"),
                                    (b"content-length", str(len(wire)).encode()),
                                    (b"x-load-bytes", str(len(raw)).encode()),
                                    (b"x-load-sha256", hashlib.sha256(raw).hexdigest().encode())])
                    await send(dict(start, headers=headers))
                    start = None
                    message = dict(message, body=wire)
            await send(message)

        await self.app(scope, receive, encode)
