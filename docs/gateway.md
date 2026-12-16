# Configure the gateway

Mediaware is a single-user gateway for one model. It accepts JSON `POST /v1/chat/completions`, replaces user media parts with text and images, and forwards the request to the model server. Plain chat, tools, streamed responses and errors pass through.

Keep the gateway on loopback. It has no caller authentication. See the [engine matrix](engines.md) for server launch commands and [hosted providers](providers.md) for API services.

## Upstream URL

Set `UPSTREAM` to the model server's origin or API base URL, without `/chat/completions`.

| `UPSTREAM` | Forwarded to |
| --- | --- |
| `http://127.0.0.1:11434` | `http://127.0.0.1:11434/v1/chat/completions` |
| `http://127.0.0.1:8000/v1` | `http://127.0.0.1:8000/v1/chat/completions` |
| `https://generativelanguage.googleapis.com/v1beta/openai` | `.../v1beta/openai/chat/completions` |
| `https://r.openai.azure.com/openai/deployments/d?api-version=<version>` | `.../chat/completions?api-version=<version>` |

An empty path gets `/v1`. A path keeps its prefix and gets `/chat/completions`. A trailing slash is ignored, query parameters are kept, and credentials or a fragment are rejected.

## Model ID

`MEDIA_MODEL` is the exact ID both the server and the client use. List IDs from the model server's `/models` route, using the same prefix as the chat endpoint: `http://127.0.0.1:11434/v1/models` for an origin. A client request with another model gets HTTP 400. Run one gateway per model; use another port for a second model.

## Authentication

By default the gateway forwards the client's `Authorization` header to the model server. To keep the key at the gateway, set `UPSTREAM_API_KEY`; it replaces the client header. A bare key in `Authorization` is sent as `Bearer <key>`. Set `UPSTREAM_API_KEY_HEADER` for another header, such as `api-key` for Azure OpenAI. Never put keys in `UPSTREAM`.

## Start with Docker Compose

Run Compose from the repository root. The [default setup](../compose.yaml) uses Ollama on the host.

```sh
docker compose up --build -d --wait
```

Override the server and model in the same command. This example targets an engine on the host:

```sh
UPSTREAM=http://host.docker.internal:8000 MEDIA_MODEL=bridge-vllm MEDIA_MAX_IMAGES=8 \
  docker compose up --build -d --wait
```

Add `UPSTREAM_API_KEY` (and `UPSTREAM_API_KEY_HEADER` when needed) for an authenticated server. Start engines from their page in the [engine matrix](engines.md).

The container must reach the model server. On Linux, a host service bound only to loopback may need a private interface reachable from Docker. To use an existing Docling server:

```sh
DOCLING_URL=http://host.docker.internal:5001 docker compose up --build -d --wait --no-deps gateway
```

`docker compose down` stops both services. The named volume keeps downloaded Docling models.

## Run with Python

Use Python 3.11+ and a trusted [Docling Serve](https://github.com/docling-project/docling-serve/tree/v1.43.0) instance. Start Docling in a separate environment; speech and video also require FFmpeg and a speech model available to Docling.

```sh
python -m pip install 'docling-serve==1.43.0' 'docling-slim[format-audio,format-video]==2.159.0'
docling-serve run --host 127.0.0.1 --port 5001
```

In a second terminal, activate a virtual environment at the repository root and run the gateway:

```sh
python -m pip install '.[gateway]'
export DOCLING_URL=http://127.0.0.1:5001
export UPSTREAM=http://127.0.0.1:8000
export MEDIA_MODEL=bridge-vllm
export MEDIA_MAX_IMAGES=8
curl -fsS "$UPSTREAM/v1/models"
python -m llm_media_bridge.gateway
```

This example uses an origin. When `UPSTREAM` includes a path prefix, append that prefix to the model listing URL. To embed the middleware in an existing server, see [Python and ASGI](python.md).

## Settings

| Setting | Default | What it controls |
| --- | --- | --- |
| `UPSTREAM` | Required | Model server origin or API base URL. |
| `MEDIA_MODEL` | Required | Exact model ID. |
| `MEDIA_MAX_IMAGES` | `0` | Maximum images in the converted request, including history. `0` sends text only. Excess images cause an error. |
| `UPSTREAM_API_KEY` | empty | Key sent to the model server. When empty, the client `Authorization` header is forwarded. |
| `UPSTREAM_API_KEY_HEADER` | `Authorization` | Header used for `UPSTREAM_API_KEY`. |
| `GATEWAY_HOST` | `127.0.0.1` | Bind address. The Docker image listens on all interfaces for Compose forwarding. |
| `GATEWAY_PORT` | `8090` | Local port. Update the client base URL to match. |
| `DOCLING_URL` | Required | Docling Serve origin used by the gateway process. |
| `ASR_PRESET` | Docling default | Optional speech preset configured on Docling Serve. |

## Verify

Run the [local checks](testing.md) or point the live check at a running engine. The [engine matrix](engines.md) lists which configurations have passed the full media check.
