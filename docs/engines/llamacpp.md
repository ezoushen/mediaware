# llama.cpp

[llama.cpp](https://github.com/ggml-org/llama.cpp) serves GGUF models through `llama-server`. Verified with build 11960 on Apple silicon in the local inference check, for text and vision.

## Start the server

Set `MODEL` to a GGUF file. `--alias` sets the API model ID:

```sh
llama-server -m "$MODEL" --alias bridge-llamacpp --host 127.0.0.1 --port 8080 \
  --parallel 1 --ctx-size 8192 --jinja --reasoning off
```

For vision, use a multimodal GGUF and its projector:

```sh
llama-server -m "$VISION_MODEL" --mmproj "$MMPROJ" --alias vision-llamacpp \
  --host 127.0.0.1 --port 8080 --parallel 1 --ctx-size 8192 --jinja --reasoning off
```

List models with `curl -fsS http://127.0.0.1:8080/v1/models`.

## Connect the gateway

```sh
UPSTREAM=http://127.0.0.1:8080 MEDIA_MODEL=vision-llamacpp MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

From Compose, replace `127.0.0.1` with `host.docker.internal`. Use `MEDIA_MAX_IMAGES=0` with a text model.

## Notes

- The tested chat templates need `--jinja`; `--reasoning off` keeps reasoning text out of short answers.
- Image input requires the `--mmproj` projector at launch.
