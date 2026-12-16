# SGLang

[SGLang](https://docs.sglang.io) serves text and vision-language models with OpenAI-compatible APIs, including synchronous and streaming Chat Completions. This page is documented from SGLang's documentation and has not been run in this repository's checks.

## Start the server

```sh
python3 -m sglang.launch_server --model-path <model> --host 127.0.0.1 --port 30000
```

Use the `--model-path` value for the request model ID, or read the served ID from `/v1/models`. The OpenAI-compatible base URL is `http://127.0.0.1:30000/v1`. For a thinking model, add its reasoning parser or `--default-chat-template-kwargs '{"enable_thinking": false}'` as described in SGLang's Chat Completions guide.

## Connect the gateway

```sh
UPSTREAM=http://127.0.0.1:30000 MEDIA_MODEL=<model-path> MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

From Compose, use `UPSTREAM=http://host.docker.internal:30000`.

## Vision and notes

- Vision models accept interleaved text and multiple `image_url` parts. Mediaware sends base64 data URIs; confirm the model accepts data URIs with the live check before enabling images.
- With SGLang's default media policy, remote media URLs that resolve to private or loopback hosts are rejected. Mediaware sends inline data, so it does not depend on URL fetching.
- Use `MEDIA_MAX_IMAGES=0` for text-only models.
