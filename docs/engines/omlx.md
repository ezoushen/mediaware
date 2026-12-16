# oMLX

[oMLX](https://github.com/jundot/omlx) is an Apple Silicon inference server for MLX models with OpenAI- and Anthropic-compatible APIs. It serves text and vision-language models, multiple models, and optional API-key authentication. This page is documented from the oMLX README and has not been run in this repository's checks.

## Install and start

Requires macOS 15 or newer and Apple Silicon. Install the macOS app from [Releases](https://github.com/jundot/omlx/releases), or use Homebrew:

```sh
brew tap jundot/omlx https://github.com/jundot/omlx
brew install jundot/omlx/omlx
```

Put MLX-format model directories under `~/models`, then serve them without the admin UI:

```sh
omlx serve --model-dir ~/models --headless
```

The managed service uses the same defaults (`~/.omlx/models`, port 8000): `omlx start`, `omlx stop`, `omlx restart`. The OpenAI-compatible base URL is `http://127.0.0.1:8000/v1`. `/health` can return HTTP 503 while pinned models are still loading.

## Connect the gateway

List IDs with `curl -fsS http://127.0.0.1:8000/v1/models`; oMLX returns configured aliases and also accepts the directory name. Use the same ID for `MEDIA_MODEL` and the client.

```sh
UPSTREAM=http://127.0.0.1:8000 MEDIA_MODEL=<model-id> MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

From Compose, use `UPSTREAM=http://host.docker.internal:8000`.

## Vision and authentication

- Use a vision-language model and set `MEDIA_MAX_IMAGES=8`. oMLX accepts `image_url` base64 data URIs. Some checkpoints accept native video or audio, but Mediaware's transcript plus sampled frames works with any supported VLM.
- Start with `--api-key <secret>` to require authentication. oMLX refuses non-loopback binds without a key. The gateway forwards a client `Authorization: Bearer` header; alternatively set `UPSTREAM_API_KEY=<secret>` on the gateway.
- Mediaware calls `/v1/chat/completions` only. oMLX's `/v1/messages` and transcription endpoints are outside this path.

## Notes

- One gateway serves one model ID. Run another gateway on a different port for a second model.
- Validate with the [live check](../testing.md) after installing oMLX.
