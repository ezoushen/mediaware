# Embed in an existing server

The core package uses only the Python standard library. Install it with `python -m pip install .`. Supply a [provider](../llm_media_bridge/provider.py) scoped to the authorized caller. Its `submit` method takes a binary stream and returns an opaque ID. Its `read` method returns a status and any available text or images with source locations.

```python
from llm_media_bridge import MediaBridge

async def prepare_chat(provider, chat_request):
    return await MediaBridge(provider, max_images=8).prepare(chat_request)
```

## ASGI middleware

Register [MediaMiddleware](../llm_media_bridge/asgi.py) and set `scope["media_enabled"]` after authenticating the caller. The optional `enabled(scope)` predicate runs before buffering. The resolver `resolve(scope, model)` runs after buffering. Return `None` to leave the request to the host or a `MediaBridge` for the chosen model.

```python
from llm_media_bridge.asgi import MediaMiddleware

app.add_middleware(MediaMiddleware, resolve=resolve,
                   enabled=lambda scope: scope.get("media_enabled", False))
```

Without a resolver or `LLM_MEDIA_BRIDGE_FACTORY` the middleware is inert. Without a predicate, the body limit applies to every JSON chat request on the configured route, even when the resolver returns `None`.

## Direct vLLM middleware

The [single-user factory](../examples/local_docling.py) illustrates direct middleware loading. Set `DOCLING_URL`, `MEDIA_MODEL`, `MEDIA_MAX_IMAGES` and `MODEL_PATH` first. Use the environment that runs vLLM. The engine checks used the standalone gateway. Direct middleware loading remains unverified.

```sh
python -m pip install . httpx
export PYTHONPATH="$PWD/examples${PYTHONPATH:+:$PYTHONPATH}"
export LLM_MEDIA_BRIDGE_FACTORY=local_docling:resolve
vllm serve "$MODEL_PATH" --host 127.0.0.1 --served-model-name "$MEDIA_MODEL" \
  --middleware llm_media_bridge.asgi.MediaMiddleware
```
