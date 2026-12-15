"""Request-only ASGI adapter. All responses, including SSE, stream from the host."""

import json
import os
from importlib import import_module

from .chat import MediaError


async def _error(send, status, message):
    body = json.dumps({"error": {"message": message, "type": "media_error"}}).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": status, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class MediaMiddleware:
    """Check enabled(scope) before reading JSON, then resolve(scope, model) for conversion."""

    def __init__(self, app, *, resolve=None, enabled=None, max_body_bytes=16 * 1024 * 1024):
        self.app = app
        self.enabled = enabled
        self.max_body_bytes = max_body_bytes
        # CLI hosts such as vLLM construct the middleware with just the app.
        if resolve is None and (path := os.getenv("LLM_MEDIA_BRIDGE_FACTORY")):
            module, name = path.split(":")
            resolve = getattr(import_module(module), name)
        self.resolve = resolve

    async def __call__(self, scope, receive, send):
        if (self.resolve is None or scope["type"] != "http" or scope["method"] != "POST"
                or scope["path"] != "/v1/chat/completions"
                or (self.enabled is not None and not self.enabled(scope))):
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        if headers.get(b"content-type", b"").split(b";")[0].strip().lower() != b"application/json":
            return await self.app(scope, receive, send)

        raw = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            chunk = event.get("body", b"")
            if len(raw) + len(chunk) > self.max_body_bytes:
                return await _error(send, 413, "Inline chat request too large")
            raw.extend(chunk)
            if not event.get("more_body"):
                break
        try:
            body = json.loads(raw)
        except ValueError:
            body = None  # Replay malformed JSON for ordinary host validation.
        if isinstance(body, dict) and isinstance(body.get("model"), str):
            try:
                bridge = self.resolve(scope, body["model"])
                prepared = await bridge.prepare(body) if bridge is not None else body
            except MediaError as exc:
                return await _error(send, exc.status, str(exc))
            if prepared is not body:
                raw = json.dumps(prepared, separators=(",", ":")).encode()
                new_headers = [(k, v) for k, v in scope["headers"]
                               if k not in (b"content-length", b"transfer-encoding")]
                new_headers.append((b"content-length", str(len(raw)).encode()))
                scope = dict(scope, headers=new_headers)

        sent = False

        async def replay():
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(raw), "more_body": False}

        return await self.app(scope, replay, send)
