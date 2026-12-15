"""Translate inline user attachments before a chat server validates the request."""

import asyncio
import base64
from dataclasses import dataclass
from io import BytesIO

from .provider import MediaProvider, matches_format

_INPUTS = ("file", "input_audio", "video_url")


class MediaError(Exception):
    def __init__(self, status, message):
        super().__init__(message)
        self.status = status


def _decode(part):
    kind = part["type"]
    try:
        value = part[kind]
        if kind == "input_audio":
            mime, encoded = "audio/wav", value["data"]
            if value["format"] != "wav":
                raise ValueError
        else:
            mime, key = ("application/pdf", "file_data") if kind == "file" else ("video/mp4", "url")
            prefix = f"data:{mime};base64,"
            if not value[key].startswith(prefix):
                raise ValueError
            encoded = value[key][len(prefix):]
        data = base64.b64decode(encoded, validate=True)
    except (AttributeError, KeyError, TypeError, ValueError):
        raise MediaError(400, "Expected an inline base64 PDF, WAV or MP4") from None
    if not matches_format(mime, data):
        raise MediaError(400, "Attachment does not match its declared format")
    return mime, data


@dataclass(frozen=True)
class MediaBridge:
    """Bind an authorized provider to a target model's output capabilities."""

    provider: MediaProvider
    max_images: int = 0
    timeout_s: float = 30

    async def _convert(self, part):
        mime, data = _decode(part)
        try:
            job = await asyncio.to_thread(self.provider.submit, BytesIO(data), content_type=mime)
            while True:
                result = await asyncio.to_thread(self.provider.read, job)
                if result.status != "pending":
                    break
                await asyncio.sleep(0.1)
        except (TimeoutError, MediaError):
            raise
        except Exception:
            raise MediaError(502, "Media provider request failed") from None
        if result.status != "ready":
            raise MediaError(502, "Media provider could not complete the attachment")

        content = []
        for item in result.parts:
            if item.content_type == "text/plain" and isinstance(item.data, str) and item.data.strip():
                content.append({"type": "text", "text": item.label() + item.data})
            elif self.max_images and item.content_type in ("image/jpeg", "image/png") and item.data:
                if label := item.label():
                    content.append({"type": "text", "text": label.strip()})
                encoded = base64.b64encode(item.data).decode("ascii")
                url = f"data:{item.content_type};base64,{encoded}"
                content.append({"type": "image_url", "image_url": {"url": url}})
        if not content:
            raise MediaError(422, "No usable media evidence for this model")
        return content

    async def prepare(self, request: dict) -> dict:
        """Return the original request when no user attachment needs conversion."""
        messages = request.get("messages")
        if not isinstance(messages, list):
            return request
        output = messages.copy()
        changed = False
        images = 0
        try:
            async with asyncio.timeout(self.timeout_s):
                for i, message in enumerate(messages):
                    content = message.get("content") if isinstance(message, dict) else None
                    if not isinstance(content, list):
                        continue
                    parts = []
                    for part in content:
                        kind = part.get("type") if isinstance(part, dict) else None
                        if message.get("role") == "user" and kind in _INPUTS:
                            parts.extend(await self._convert(part))
                        else:
                            parts.append(part)
                    images += sum(isinstance(p, dict) and p.get("type") == "image_url" for p in parts)
                    if parts != content:
                        changed = True
                        if not self.max_images:
                            if not all(isinstance(p, dict) and p.get("type") == "text"
                                       and isinstance(p.get("text"), str) for p in parts):
                                raise MediaError(422, "Text-only model requires text for every part")
                            parts = "\n".join(p["text"] for p in parts)
                        output[i] = dict(message, content=parts)
        except TimeoutError:
            raise MediaError(504, "Media processing timed out") from None
        if not changed:
            return request
        if images > self.max_images:
            raise MediaError(422, "Request exceeds the configured image limit")
        return dict(request, messages=output)
