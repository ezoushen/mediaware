# vLLM

[vLLM](https://docs.vllm.ai) serves models with an OpenAI-compatible API. Verified with vLLM 0.35.0 and the Metal plugin on Apple silicon; the Linux CUDA/ROCm example is documented, not run in this repository.

## Start the server

On Apple silicon with the Metal plugin, set `MLX_MODEL` to the local MLX model directory:

```sh
vllm serve "$MLX_MODEL" --host 127.0.0.1 --port 8000 --served-model-name bridge-vllm \
  --max-model-len 8192 --max-num-seqs 1 --gpu-memory-utilization 0.15 \
  --default-chat-template-kwargs '{"enable_thinking":false}'
```

On NVIDIA or AMD Linux:

```sh
vllm serve <model> --host 127.0.0.1 --port 8000 --served-model-name <id> \
  --max-model-len 8192 --limit-mm-per-prompt image=8
```

`--limit-mm-per-prompt image=8` raises the per-prompt image limit for vision models so a request can include several extracted frames. Match the value to `MEDIA_MAX_IMAGES`.

## Connect the gateway

Use the served model ID for both `MEDIA_MODEL` and the client. From Compose with the server on the host:

```sh
UPSTREAM=http://host.docker.internal:8000 MEDIA_MODEL=bridge-vllm MEDIA_MAX_IMAGES=8 \
  docker compose up --build -d --wait
```

With Python on the host, use `UPSTREAM=http://127.0.0.1:8000`. For an API key, start vLLM with `--api-key <key>` and set `UPSTREAM_API_KEY=<key>` on the gateway.

## Notes

- vLLM also supports direct ASGI middleware in its server process; see [Python and ASGI](../python.md#direct-vllm-middleware). The standalone gateway is the verified path.
- Text-only requests use `MEDIA_MAX_IMAGES=0`.
