# Configure the gateway

Run one [gateway](../llm_media_bridge/gateway.py) per model. Use the exact ID from the engine's `/v1/models` response for `MEDIA_MODEL`. Set `UPSTREAM` to the engine origin without `/v1`.

Keep the gateway on loopback for one trusted user. It has no caller authentication. It forwards the request's `Authorization` header only to the model server.

## Choose a model server

These vision examples use Apple silicon. For a text model, use its served ID and set `MEDIA_MAX_IMAGES=0`.

| Engine | Native `UPSTREAM` | `MEDIA_MODEL` | Vision model |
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

## Start with Docker Compose

Run Compose from the repository root. The [default setup](../compose.yaml) uses Ollama on the host. To include pictures and video frames, run `MEDIA_MAX_IMAGES=8 docker compose up --build -d --wait`.

For vLLM, set the host address and the served model ID in the same command.

```sh
UPSTREAM=http://host.docker.internal:8000 MEDIA_MODEL=bridge-vllm MEDIA_MAX_IMAGES=8 \
  docker compose up --build -d --wait
```

For TensorFold, use `UPSTREAM=http://host.docker.internal:8080` and `MEDIA_MODEL=vision-tensorfold`.

The container must be able to reach the model server. On Linux, a host service bound only to loopback may need a private interface reachable from Docker.

If you already run Docling, start just the gateway with your Docling origin.

```sh
DOCLING_URL=http://host.docker.internal:5001 docker compose up --build -d --wait --no-deps gateway
```

Run `docker compose down` to stop both services. The named volume keeps downloaded models for the next start.

## Run with Python

Use Python 3.11+ and a trusted [Docling Serve](https://github.com/docling-project/docling-serve/tree/v1.43.0) instance. If you need Docling, start it in a separate Python environment. Speech and video also require FFmpeg and a speech model available to Docling.

```sh
python -m pip install 'docling-serve==1.43.0' 'docling-slim[format-audio,format-video]==2.159.0'
docling-serve run --host 127.0.0.1 --port 5001
```

In a second terminal, activate a virtual environment at the repository root. This example connects to Ollama with vision enabled.

```sh
python -m pip install '.[gateway]'
export DOCLING_URL=http://127.0.0.1:5001
export UPSTREAM=http://127.0.0.1:11434
export MEDIA_MODEL=qwen3.5:4b
export MEDIA_MAX_IMAGES=8
curl -fsS "$UPSTREAM/v1/models"
python -m llm_media_bridge.gateway
```

## Settings

| Setting | What it controls |
| --- | --- |
| `MEDIA_MAX_IMAGES` | Defaults to `0` for text and transcripts. A positive value enables pictures and frames. It limits the total images in a converted request, including history. Excess images cause an error. |
| `ASR_PRESET` | Optional name of a speech preset configured on Docling Serve. Omit it to use the server default. |
| `GATEWAY_PORT` | Defaults to `8090`. Use a separate process and port for each additional model. |
| `GATEWAY_HOST` | Native Python defaults to `127.0.0.1`. The Docker image listens on all container interfaces so Compose can forward the local port. |
