"""Example for a private single-user endpoint with a trusted Docling server."""

import os

import httpx

from llm_media_bridge import MediaBridge
from llm_media_bridge.docling import DoclingProvider

client = httpx.Client(base_url=os.environ["DOCLING_URL"], timeout=15, trust_env=False)
target = os.environ["MEDIA_MODEL"]
image_limit = int(os.environ.get("MEDIA_MAX_IMAGES", "0"))


def resolve(scope, model):
    if model != target:
        return None
    return MediaBridge(DoclingProvider(client), max_images=image_limit)
