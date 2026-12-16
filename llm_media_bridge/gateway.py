"""Optional single-user Chat Completions gateway for a trusted model server."""

import json

import httpx
from starlette.datastructures import Headers
from starlette.requests import Request
from starlette.responses import JSONResponse, StreamingResponse
from starlette.routing import Router

from .asgi import MediaMiddleware
from .chat import MediaBridge, MediaError


def _error(status, message):
    return JSONResponse({"error": {"message": message}}, status)


def create_app(*, upstream, model, provider_factory, max_images=0,
               api_key=None, api_key_header="Authorization"):
    """Build an ASGI app for one model. The factory supplies a provider per request."""
    base = httpx.URL(upstream)
    if (base.scheme not in ("http", "https") or not base.host or base.userinfo
            or base.fragment):
        raise ValueError("Expected an HTTP(S) origin or base URL without credentials or fragment")
    if not model.strip() or max_images < 0:
        raise ValueError("Expected a model ID and a nonnegative image limit")
    if api_key and (not api_key_header.strip() or any(c in api_key_header for c in "\r\n:")):
        raise ValueError("Expected a valid upstream API key header name")
    prefix = base.path.rstrip("/") or "/v1"
    url = base.copy_with(path=prefix + "/chat/completions")

    def resolve(scope, name):
        if name != model:
            raise MediaError(400, "Expected the configured model")
        return MediaBridge(provider_factory(), max_images=max_images)

    async def forward(scope, receive, send):
        request = Request(scope, receive)
        raw = await request.body()
        try:
            body = json.loads(raw)
        except ValueError:
            body = None
        if not isinstance(body, dict) or body.get("model") != model:
            return await _error(400, "Expected the configured model")(scope, receive, send)
        headers = {"content-type": "application/json"}
        if api_key:
            value = api_key
            if api_key_header.lower() == "authorization" and " " not in api_key.strip():
                value = f"Bearer {api_key}"
            headers[api_key_header] = value
        elif auth := request.headers.get("authorization"):
            headers["authorization"] = auth
        async with httpx.AsyncClient(timeout=120, trust_env=False) as client:
            outgoing = client.build_request("POST", url, content=raw, headers=headers)
            try:
                reply = await client.send(outgoing, stream=True)
            except httpx.TimeoutException:
                return await _error(504, "Model server timed out")(scope, receive, send)
            except httpx.RequestError:
                return await _error(502, "Model server unavailable")(scope, receive, send)
            try:
                keep = {k: reply.headers[k] for k in ("content-type", "retry-after", "x-request-id")
                        if k in reply.headers}
                response = StreamingResponse(reply.aiter_bytes(), status_code=reply.status_code, headers=keep)
                await response(scope, receive, send)
            finally:
                await reply.aclose()

    bridge = MediaMiddleware(forward, resolve=resolve)

    async def gateway(scope, receive, send):
        if scope["type"] != "http":
            return await Router()(scope, receive, send)
        if scope["path"] != "/v1/chat/completions" or scope["method"] != "POST":
            return await _error(404, "Chat endpoint only")(scope, receive, send)
        types = Headers(scope=scope).getlist("content-type")
        if len(types) != 1 or types[0].split(";")[0].strip().lower() != "application/json":
            return await _error(415, "Expected JSON")(scope, receive, send)
        await bridge(scope, receive, send)

    return gateway


def main():
    """Run the gateway on loopback unless the deployment selects a bind address."""
    import os

    import uvicorn

    from .docling import DoclingProvider

    with httpx.Client(base_url=os.environ["DOCLING_URL"], timeout=15, trust_env=False) as client:
        app = create_app(upstream=os.environ["UPSTREAM"], model=os.environ["MEDIA_MODEL"],
                         provider_factory=lambda: DoclingProvider(client, asr_preset=os.getenv("ASR_PRESET")),
                         max_images=int(os.getenv("MEDIA_MAX_IMAGES", "0")),
                         api_key=os.getenv("UPSTREAM_API_KEY") or None,
                         api_key_header=os.getenv("UPSTREAM_API_KEY_HEADER") or "Authorization")
        uvicorn.run(app, host=os.getenv("GATEWAY_HOST", "127.0.0.1"),
                    port=int(os.getenv("GATEWAY_PORT", "8090")))


if __name__ == "__main__":
    main()
