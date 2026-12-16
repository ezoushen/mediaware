# LM Studio

[LM Studio](https://lmstudio.ai) runs local models on macOS, Windows and Linux and exposes OpenAI-compatible Chat Completions with text and image inputs. This page is documented from LM Studio's developer docs and has not been run in this repository's checks.

## Start the server

Install LM Studio, download a model, then start the server from the Developer tab or the CLI:

```sh
lms server start --port 1234
lms load <model>
```

The OpenAI-compatible base URL is `http://127.0.0.1:1234/v1`.

## Connect the gateway

List loaded IDs with `curl -fsS http://127.0.0.1:1234/v1/models` and use the exact ID for `MEDIA_MODEL` and the client.

```sh
UPSTREAM=http://127.0.0.1:1234 MEDIA_MODEL=<model-id> MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

From Compose, use `UPSTREAM=http://host.docker.internal:1234`.

## Vision and authentication

- Load a vision-language model and set `MEDIA_MAX_IMAGES=8`. Mediaware sends `image_url` data URIs in Chat Completions.
- The local server requires no key by default. If API-token authentication is enabled in Server Settings, create a token and set `UPSTREAM_API_KEY` to it; the gateway sends it as `Authorization: Bearer`.
- Load a model before a request reaches the server.
