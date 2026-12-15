# Mediaware

Ask a chat model about a PDF, WAV or MP4 through one OpenAI-compatible endpoint. Mediaware sends the model page text and timestamped speech. A vision model can also receive embedded pictures and sampled video frames.

For example, a text model can answer *“What did the speaker say at the start?”* A vision model can also answer *“Which side of the screen was the red square on?”* The model server receives ordinary chat content. It never has to decode the MP4.

| If you want to… | Use |
| --- | --- |
| Start the gateway and Docling together | [Use Docker Compose](#start-with-docker-compose) |
| Run the gateway in a Python environment | [Run the gateway](#run-the-gateway) |
| Select models and callers inside a Python service | [Embed the bridge](#embed-in-an-existing-server) |
| Upload once and read a page or time range later | [Stage media for an agent](#stage-media-for-an-agent) |

## Start with Docker Compose

Run your model server on the host. [Compose](compose.yaml) starts Mediaware and a CPU version of Docling Serve with FFmpeg. Only the gateway publishes a port, on `127.0.0.1:8090`. Keep it local because the gateway has no caller authentication.

With Ollama running, use these commands from the checkout.

```sh
ollama pull qwen3.5:4b
docker compose up --build -d --wait
curl -fsS http://127.0.0.1:8090/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3.5:4b","messages":[{"role":"user","content":"Which planet is known as the red planet? One word."}]}'
```

The answer should include **Mars**. The first build can take several minutes. Use `docker compose logs -f docling` to follow startup. For a PDF, WAV or MP4, see [Ask about a file](#3-ask-about-a-file). Install `httpx` if you run the Python example on the host.

The bundled [Docling server](docker/docling_server.py) reads selectable PDF text and embedded pictures. For scanned pages, use an external Docling instance with OCR. On the first audio or video request, Docling downloads Whisper Tiny. If that takes longer than the conversion deadline, retry after the download finishes.

By default Mediaware sends text and transcripts. To include pictures and video frames, run `MEDIA_MAX_IMAGES=8 docker compose up -d --wait`. For another engine, set its origin and exact served model ID in the same command. For example, with the [vLLM configuration below](#1-start-the-services), run

```sh
UPSTREAM=http://host.docker.internal:8000 MEDIA_MODEL=bridge-vllm MEDIA_MAX_IMAGES=8 \
  docker compose up --build -d --wait
```

For TensorFold use `UPSTREAM=http://host.docker.internal:8080` and `MEDIA_MODEL=vision-tensorfold`. The model server must be reachable from the container. On Linux a host service bound only to loopback may need a private interface reachable from Docker. Leave `/v1` off `UPSTREAM`.

If you already run Docling, start just the gateway with your Docling origin.

```sh
DOCLING_URL=http://host.docker.internal:5001 docker compose up --build -d --wait --no-deps gateway
```

Run `docker compose down` to stop both services. The named volume keeps downloaded models for the next start.

## Run the gateway

You need Python 3.11+, a trusted [Docling Serve](https://github.com/docling-project/docling-serve/tree/v1.43.0) instance and one model server with an OpenAI-compatible Chat Completions endpoint. The gateway runs on `127.0.0.1` for one trusted user. It does no caller authentication. It forwards the request's `Authorization` header only to the model server.

### 1. Start the services

Use separate terminals for the services. If you already run them, skip to [gateway configuration](#2-configure-the-gateway).

**Docling** handles conversion. In a separate Python environment, install Docling Serve and start it on loopback. Speech and video also require FFmpeg and a speech model available to Docling.

```sh
python -m pip install 'docling-serve==1.43.0' 'docling-slim[format-audio,format-video]==2.159.0'
docling-serve run --host 127.0.0.1 --port 5001
```

**Choose one model server.** These examples use vision models tested locally on Apple silicon with Ollama 0.40.22, vLLM 0.35.0 with Metal, and TensorFold 1.4.3. For a text model, use its own served ID and set `MEDIA_MAX_IMAGES=0`. See [the test configurations](#reproduce-the-three-engine-check) for text examples.

| Engine | `UPSTREAM` | `MEDIA_MODEL` | Vision model |
| --- | --- | --- | --- |
| Ollama | `http://127.0.0.1:11434` | `qwen3.5:4b` | Ollama's Qwen3.5 4B package |
| vLLM with Metal | `http://127.0.0.1:8000` | `bridge-vllm` | MLX Qwen3.5-4B-6bit |
| TensorFold | `http://127.0.0.1:8080` | `vision-tensorfold` | LiquidAI/LFM3-VL-2B-MLX-4bit |

**Ollama.** Start `ollama serve` if the service is stopped. In another terminal, fetch the model if needed.

```sh
ollama pull qwen3.5:4b
```

**vLLM.** Set `MLX_MODEL` to the local model directory. This example uses the Metal plugin.

```sh
vllm serve "$MLX_MODEL" --host 127.0.0.1 --port 8000 --served-model-name bridge-vllm \
  --max-model-len 8192 --max-num-seqs 1 --gpu-memory-utilization 0.15 \
  --default-chat-template-kwargs '{"enable_thinking":false}'
```

**TensorFold.** Set `LFM3_VL` to the local vision model directory. Enable image input so the server accepts frames.

```sh
tensorfold-native serve "$LFM3_VL" --host 127.0.0.1 --port 8080 --name vision-tensorfold \
  --context 8192 --no-thinking --no-update-check --vision --vision-max-images 8
```

### 2. Configure the gateway

From the checkout, activate a Python virtual environment and use the origin and model ID for your server. This example uses Ollama. Check that `/v1/models` on the **engine** lists the exact ID. Leave `/v1` off `UPSTREAM`.

```sh
python -m pip install '.[gateway]'
export DOCLING_URL=http://127.0.0.1:5001
export UPSTREAM=http://127.0.0.1:11434
export MEDIA_MODEL=qwen3.5:4b
export MEDIA_MAX_IMAGES=8
curl -fsS "$UPSTREAM/v1/models"
python -m llm_media_bridge.gateway
```

| Setting | What it controls |
| --- | --- |
| `MEDIA_MAX_IMAGES` | Defaults to `0` for text and transcripts. A positive value enables pictures and frames. It limits the total images in a converted request, including history. Excess images cause an error. |
| `ASR_PRESET` | Optional name of a speech preset configured on Docling Serve. Omit it to use the server default. |
| `GATEWAY_PORT` | Defaults to `8090`. Use a separate process and port for each additional model. |
| `GATEWAY_HOST` | Native Python defaults to `127.0.0.1`. The Docker image listens on all container interfaces so Compose can forward the local port. |

### 3. Ask about a file

Set your client's base URL to `http://127.0.0.1:8090/v1`. The [gateway](llm_media_bridge/gateway.py) exposes only JSON `POST /v1/chat/completions`. This applies to Ollama too. Use the engine directly for model discovery and native routes such as `/api/chat`.

In another terminal, use the same Python environment. Save this as `ask.py` and put a short, text-based PDF named `sample.pdf` beside it. If page one mentions Lisbon as the only city, the expected answer is `Lisbon`.

```python
import base64
import os
from pathlib import Path

import httpx

pdf = base64.b64encode(Path("sample.pdf").read_bytes()).decode()
parts = [
    {"type": "file", "file": {"file_data": "data:application/pdf;base64," + pdf}},
    {"type": "text", "text": "Which city is named on page 1? Give just the answer."},
]
reply = httpx.post("http://127.0.0.1:8090/v1/chat/completions", timeout=90, json={
    "model": os.environ["MEDIA_MODEL"], "temperature": 0, "messages": [{"role": "user", "content": parts}],
})
print(reply.raise_for_status().json()["choices"][0]["message"]["content"])
```

Run the script from the directory containing the file, using the model ID from step 2.

```sh
MEDIA_MODEL=qwen3.5:4b python ask.py
```

For a video question, replace the `pdf` and `parts` assignments with the following. Choose a short clip with audible speech and a clear first frame.

```python
video = base64.b64encode(Path("sample.mp4").read_bytes()).decode()
parts = [
    {"type": "video_url", "video_url": {"url": "data:video/mp4;base64," + video}},
    {"type": "text", "text": "What color fills the first frame? Give just the answer."},
]
```

To check speech separately, change only the question to ask what the speaker said. For audio alone, use bare base64 in the WAV part.

```python
audio = base64.b64encode(Path("sample.wav").read_bytes()).decode()
parts = [
    {"type": "input_audio", "input_audio": {"format": "wav", "data": audio}},
    {"type": "text", "text": "What is the first word the speaker says?"},
]
```

## Input contract

Only `user` attachments are converted. Inline PDF and MP4 parts require the data URI prefixes shown above. The bridge never fetches an attachment URL or opens a path supplied in a prompt. Ordinary chat requests pass through. Tools and generation settings stay in the request. For streaming, send `"stream": true` and consume server-sent events. An interrupted stream can end before `[DONE]`.

- **PDF** text carries page numbers when the provider supplies them. A vision model can also see extracted pictures. The adapter reads text and pictures only. Use a PDF with selectable text for the first check.
- **WAV and MP4** speech carries time ranges. The [Docling adapter](llm_media_bridge/docling.py) requires a nonempty transcript even for video. Silent clips need a different provider policy.
- **Video vision** uses frames sampled by Docling. The image limit cannot change the sampling interval. Brief events between samples can be missed. The [live check](#reproduce-the-three-engine-check) explains how to test frame order.

### Troubleshooting

| Symptom | What to check |
| --- | --- |
| HTTP 400 | Match the configured model ID and check the attachment's field names, base64 and file signature. |
| HTTP 404 or 415 | Use `POST /v1/chat/completions` with a single `Content-Type: application/json` header. |
| HTTP 413 | The 16 MiB request limit includes base64 and history. [Stage a large file](#stage-media-for-an-agent) to avoid resending it. |
| HTTP 422 | Check for usable content and count all images across the conversation. Use a vision model for a message that also contains native images. |
| HTTP 502 or 504 | Check the provider and model server separately. Inline conversion has a 30-second deadline. A timeout stops waiting and can leave a provider job running. |
| Speech works but the model misses the scene | Check that Docling returned frames, the engine accepts images and `MEDIA_MAX_IMAGES` is positive. For Ollama Qwen3.5, the vision checks used `"reasoning_effort": "none"` in the request. |

## Embed in an existing server

The core package uses only the Python standard library. Install it with `python -m pip install .`. Supply a [provider](llm_media_bridge/provider.py) scoped to the authorized caller. Its `submit` method takes a binary stream and returns an opaque ID. Its `read` method returns a status and any available text or images with source locations.

```python
from llm_media_bridge import MediaBridge

async def prepare_chat(provider, chat_request):
    return await MediaBridge(provider, max_images=8).prepare(chat_request)
```

For an ASGI host, register [MediaMiddleware](llm_media_bridge/asgi.py). The optional `enabled(scope)` predicate runs before buffering. The model resolver runs after buffering. Return `None` to leave the request to the host or a `MediaBridge` for the chosen model. Authenticate before conversion.

```python
from llm_media_bridge.asgi import MediaMiddleware

app.add_middleware(MediaMiddleware, resolve=resolve,
                   enabled=lambda scope: scope.get("media_enabled", False))
```

Without a resolver or `LLM_MEDIA_BRIDGE_FACTORY` the middleware is inert. Without a predicate, the body limit applies to every JSON chat request on the configured route, even when the resolver returns `None`.

For vLLM, the [single-user factory](examples/local_docling.py) illustrates direct middleware loading. Set `DOCLING_URL`, `MEDIA_MODEL`, `MEDIA_MAX_IMAGES` and `MODEL_PATH` first. Use the environment that runs vLLM. The engine checks used the standalone gateway. Direct middleware loading remains unverified.

```sh
python -m pip install . httpx
export PYTHONPATH="$PWD/examples${PYTHONPATH:+:$PYTHONPATH}"
export LLM_MEDIA_BRIDGE_FACTORY=local_docling:resolve
vllm serve "$MODEL_PATH" --host 127.0.0.1 --served-model-name "$MEDIA_MODEL" \
  --middleware llm_media_bridge.asgi.MediaMiddleware
```

## Stage media for an agent

Use the [separate ASGI example](examples/staged.py) when a file is too large for inline chat or an agent needs to reread it. Install `mcp==1.30.0` in the host environment. Serve the returned app behind authentication with ASGI lifespan enabled.

```python
from examples.staged import media_app

app = media_app(resolve_authorized_provider, max_upload_bytes=32 * 1024 * 1024,
                max_output_bytes=256 * 1024, wait_s=5)
```

1. Implement `resolve_authorized_provider(scope)`. Recheck identity, conversation and expiry on every call. Return the same provider instance for an authorized conversation or `None`. The example keeps state in one process.
2. Send raw bytes to `POST /media` with the file's MIME type. Save the `id` from the HTTP 202 response. Each upload creates a new job. Include the ID in the prompt and let the agent work while conversion runs.
3. Connect an MCP client to `/mcp`. Call `media_read` with the ID and optionally a one-based PDF `page` or a time interval such as `start_s=10, end_s=20`. A `pending` result includes `retry_after_s`. For `too_large`, narrow the selection. A partial read only covers the selected interval or page.

## Verification

Run from the checkout in a virtual environment. The tests use fixtures and local HTTP listeners. They need no model downloads.

```sh
python -m pip install '.[gateway]' 'mcp==1.30.0'
python -m unittest discover -s checks
```

### Reproduce the three-engine check

The [live check](checks/gateway_live.py) runs against one or more existing loopback engines with no API key requirement. It starts its own gateway, Docling and speech listeners. It uses Apple silicon, Python 3.12, uv, curl, FFmpeg with libx264, the macOS Samantha voice and a local Breeze-ASR-25-mlx directory. Export its path as `ASR_MODEL`. The test uses native PDF extraction and local MLX Whisper. It does not measure OCR or general model accuracy.

To check text-only conversion, set `LFM` to the LFM2.5-1.2B-Instruct Q4_K_M GGUF file and `LFM3` to the LFM3-1.7B-MLX-4bit directory. Use the vLLM command in step 1. With Ollama running, import the text model. Stop the TensorFold vision example before reusing port 8080 for its text model.

```sh
mkdir -p .scratch
printf 'FROM %s\nPARAMETER temperature 0\nPARAMETER num_ctx 8192\n' "$LFM" > .scratch/Modelfile
ollama create bridge-ollama:latest -f .scratch/Modelfile
tensorfold-native serve "$LFM3" --host 127.0.0.1 --port 8080 --name bridge-tensorfold \
  --context 8192 --no-thinking --no-update-check
```

In the test terminal, create one file per target. Pass only the files for engines you started. To test a separately installed wheel, set `GATEWAY_PYTHON` to the absolute path of its Python interpreter.

```sh
bash checks/setup.sh
uv pip install --python .scratch/venv/bin/python '.[gateway]' mcp==1.30.0 mlx-whisper==0.4.3 reportlab==5.1.3
echo '{"origin":"http://127.0.0.1:11434","model":"bridge-ollama:latest"}' > .scratch/ollama.json
echo '{"origin":"http://127.0.0.1:8080","model":"bridge-tensorfold"}' > .scratch/tensorfold.json
echo '{"origin":"http://127.0.0.1:8000","model":"bridge-vllm"}' > .scratch/vllm.json
echo '{"origin":"http://127.0.0.1:8000","model":"bridge-vllm","max_images":8}' > .scratch/vision.json
.scratch/venv/bin/python -u -m checks.gateway_live \
  .scratch/ollama.json .scratch/tensorfold.json .scratch/vllm.json .scratch/vision.json
```

Each target must answer Mars in ordinary chat, Lisbon and Juniper from different PDF pages, pineapple from WAV and MP4 speech, and banana from the second half of a longer WAV. The vision target must also identify the blue frame. The check requires completed streams and HTTP 400 for a malformed file.

For video on Ollama and TensorFold, use the vision settings in steps 1 and 2 and the [MP4 example](#3-ask-about-a-file). For a stronger check, create a 16-second clip that switches from red to blue at 8 seconds. Reverse the scenes without changing the audio. With frames sampled at 0 and 10 seconds, the answers should change from “red, blue” to “blue, red” while the transcript stays the same.
