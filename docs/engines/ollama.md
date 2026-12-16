# Ollama

[Ollama](https://ollama.com) serves text and vision models with an OpenAI-compatible API. Verified with Ollama 0.40.22 on Apple silicon using the full media check.

## Start the model server

Start the service if it is not running. In another terminal, fetch the vision example model.

```sh
ollama serve
ollama pull qwen3.5:4b
```

List served IDs with `curl -fsS http://127.0.0.1:11434/v1/models`. For transcripts only, any text model works.

## Connect the gateway

Compose uses this server by default. Run from the repository root:

```sh
docker compose up --build -d --wait
```

Enable vision with `MEDIA_MAX_IMAGES=8 docker compose up -d --wait`. With Python on the host:

```sh
UPSTREAM=http://127.0.0.1:11434 MEDIA_MODEL=qwen3.5:4b MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

Ollama needs no API key. Set `MEDIA_MODEL` to the exact served tag, including `:latest` when used.

## Notes

- For Qwen3.5 vision requests, the check used `"reasoning_effort": "none"` in the chat request.
- `MEDIA_MAX_IMAGES=0` sends page text and timestamps to a text-only model.
