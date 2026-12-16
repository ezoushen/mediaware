# TensorRT-LLM

[TensorRT-LLM](https://nvidia.github.io/TensorRT-LLM/) serves models on NVIDIA GPUs with `trtllm-serve`, an OpenAI-compatible server exposing `/v1/chat/completions`, `/v1/completions` and `/v1/models`. This page is documented from NVIDIA's documentation and has not been run in this repository's checks.

## Start the server

```sh
trtllm-serve <model> --host 127.0.0.1 --port 8000
```

The OpenAI-compatible base URL is `http://127.0.0.1:8000/v1`. Read the served model ID from `GET /v1/models` and use it as `MEDIA_MODEL`.

For multimodal models, disable block reuse and pass a configuration file:

```sh
cat > config.yml <<'EOF'
kv_cache_config:
    enable_block_reuse: false
EOF
trtllm-serve <multimodal-model> --host 127.0.0.1 --port 8000 --config ./config.yml
```

## Connect the gateway

```sh
UPSTREAM=http://127.0.0.1:8000 MEDIA_MODEL=<served-id> MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

From Compose, use `UPSTREAM=http://host.docker.internal:8000`.

## Vision and notes

- TensorRT-LLM accepts `image_url` parts with an `http(s)` URL or a base64 data URI. Mediaware sends data URIs, so `TRTLLM_MEDIA_ALLOWED_INPUT_DIR` is not needed.
- Multimodal serving requires a chat template and is incompatible with KV-cache reuse, hence the configuration file.
- Use `MEDIA_MAX_IMAGES=0` for text-only models.
