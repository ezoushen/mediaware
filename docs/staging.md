# Stage media for an agent

Use the [separate ASGI example](../examples/staged.py) when a file is too large for inline chat or an agent needs to reread it. From the repository root, install the dependencies with `python -m pip install . mcp==1.30.0`. Serve the returned app behind authentication with ASGI lifespan enabled.

```python
from examples.staged import media_app

app = media_app(resolve_authorized_provider, max_upload_bytes=32 * 1024 * 1024,
                max_output_bytes=256 * 1024, wait_s=5)
```

1. Implement `resolve_authorized_provider(scope)`. Recheck identity, conversation and expiry on every call. Return the same provider instance for an authorized conversation or `None`. The example keeps state in one process.
2. Send raw bytes to `POST /media` with the file's MIME type. Save the `id` from the HTTP 202 response. Each upload creates a new job. Include the ID in the prompt and let the agent work while conversion runs.
3. Connect an MCP client to `/mcp`. Call `media_read` with the ID and optionally a one-based PDF `page` or a time interval such as `start_s=10, end_s=20`. A `pending` result includes `retry_after_s`. For `too_large`, narrow the selection. A partial read only covers the selected interval or page.
