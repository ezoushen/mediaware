# TGI

[Hugging Face Text Generation Inference](https://huggingface.co/docs/text-generation-inference) exposes an OpenAI-compatible Messages API from version 1.4.0. It is in maintenance mode; Hugging Face recommends vLLM or SGLang for new deployments. This page is documented from TGI's documentation and has not been run in this repository's checks.

## Start the server

With Docker and NVIDIA GPUs:

```sh
docker run --gpus all --shm-size 1g -p 8080:80 \
  -v "$PWD/data:/data" ghcr.io/huggingface/text-generation-inference:latest \
  --model-id <model>
```

The OpenAI-compatible base URL is `http://127.0.0.1:8080/v1`. TGI uses the fixed request model ID `tgi`.

## Connect the gateway

```sh
UPSTREAM=http://127.0.0.1:8080 MEDIA_MODEL=tgi MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

From Compose, use `UPSTREAM=http://host.docker.internal:8080`.

## Vision and notes

- Start a vision-language model; TGI accepts `image_url` content in Chat Completions. Mediaware sends base64 data URIs; verify data-URI acceptance on the target version.
- For text-only models, set `MEDIA_MAX_IMAGES=0`.
- `UPSTREAM` uses the port published by the container (`8080` in the Docker command).
