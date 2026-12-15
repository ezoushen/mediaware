"""Optional upload and MCP routes behind an authenticated ASGI gateway."""

import asyncio
import base64
import json
import time
from tempfile import SpooledTemporaryFile

from mcp.server.fastmcp import Context, FastMCP
from mcp.types import ImageContent, TextContent, ToolAnnotations
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.responses import JSONResponse

from llm_media_bridge.provider import matches_format


def media_app(resolve, *, max_upload_bytes, max_output_bytes, wait_s):
    """resolve(scope) returns a stable provider per authorized conversation, or None."""
    mcp = FastMCP("media", stateless_http=True, json_response=True)

    @mcp.custom_route("/media", methods=["POST"])
    async def upload(request):
        provider = resolve(request.scope)
        if provider is None:
            return JSONResponse({"error": "Access denied"}, 403)
        mime = request.headers.get("content-type", "").split(";")[0].strip().lower()
        with SpooledTemporaryFile(max_size=1024 * 1024) as source:
            file = UploadFile(source, size=0)
            async for chunk in request.stream():
                if file.size + len(chunk) > max_upload_bytes:
                    return JSONResponse({"error": "Upload too large"}, 413)
                await file.write(chunk)
            await file.seek(0)
            if not matches_format(mime, await file.read(12)):
                return JSONResponse({"error": "Expected a PDF, WAV or MP4"}, 400)
            await file.seek(0)
            if resolve(request.scope) is not provider:
                return JSONResponse({"error": "Access denied"}, 403)
            try:
                media_id = await run_in_threadpool(provider.submit, source, content_type=mime)
            except Exception:
                return JSONResponse({"error": "Media submission failed"}, 502)
        return JSONResponse({"id": media_id}, 202)

    @mcp.tool(annotations=ToolAnnotations(readOnlyHint=True), structured_output=False)
    async def media_read(ctx: Context, id: str, start_s: float | None = None,
                         end_s: float | None = None, page: int | None = None):
        """Read evidence for an upload ID. Use one PDF page or a time interval in seconds."""
        scope = ctx.request_context.request.scope
        provider = resolve(scope)
        if provider is None:
            return {"status": "expired"}
        deadline = time.monotonic() + wait_s
        while True:
            try:
                result = await run_in_threadpool(provider.read, id, start_s=start_s, end_s=end_s, page=page)
            except Exception:
                return {"status": "failed"}
            if resolve(scope) is not provider:
                return {"status": "expired"}
            if result.status != "pending":
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return {"status": "pending", "retry_after_s": 1}
            await asyncio.sleep(min(0.1, remaining))
            if resolve(scope) is not provider:
                return {"status": "expired"}
        if result.status != "ready":
            return {"status": result.status}

        coverage = "whole" if (start_s, end_s, page) == (None, None, None) else "partial"
        metadata = {"status": "ready", "coverage": coverage}
        content = [TextContent(type="text", text=json.dumps(metadata))]
        budget = max_output_bytes
        for part in result.parts:
            budget -= len(part.label().encode())
            if isinstance(part.data, str):
                budget -= len(part.data.encode())
            else:
                budget -= 4 * ((len(part.data) + 2) // 3)
            if budget < 0:
                return {"status": "too_large"}
            if part.content_type == "text/plain":
                content.append(TextContent(type="text", text=part.label() + part.data))
            elif part.content_type in ("image/png", "image/jpeg"):
                if label := part.label():
                    content.append(TextContent(type="text", text=label.strip()))
                content.append(ImageContent(type="image", mimeType=part.content_type,
                                            data=base64.b64encode(part.data).decode()))
            else:
                return {"status": "failed"}
        return content

    return mcp.streamable_http_app()
