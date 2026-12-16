# Mediaware

Ask Ollama, vLLM, oMLX, llama.cpp or another OpenAI-compatible engine about a **PDF, WAV or MP4** through the OpenAI Chat Completions API.

Mediaware sends the model page text and timestamped speech. Enable vision to include embedded pictures and sampled video frames.

## Run the gateway

Run Ollama on the host (`ollama serve` in a separate terminal if needed). Docker Compose starts Mediaware and Docling **without an `.env` file**.

```sh
git clone https://github.com/ezoushen/mediaware.git
cd mediaware
ollama pull qwen3.5:4b
docker compose up --build -d --wait
```

Configure your client's Chat Completions endpoint, then [ask about a file](docs/attachments.md).

- **Base URL** — `http://127.0.0.1:8090/v1`
- **Model** — `qwen3.5:4b`

<details>
<summary>Check the connection with curl</summary>

```sh
curl -fsS http://127.0.0.1:8090/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3.5:4b","messages":[{"role":"user","content":"Which planet is known as the red planet? One word."}]}'
```

Look for **Mars** in the reply.

</details>

Keep the gateway local because it has no caller authentication. Stop it with `docker compose down`.

## Optional Compose settings

For vision, add `MEDIA_MAX_IMAGES=8` to `.env` beside [compose.yaml](compose.yaml). For another model server, set `UPSTREAM` and `MEDIA_MODEL` together. Set `UPSTREAM_API_KEY` if the server requires authentication. Apply changes with `docker compose up -d --wait`.

| Setting | Default | What to set |
| --- | --- | --- |
| `UPSTREAM` | `http://host.docker.internal:11434` | Model server origin or base URL reachable from Docker, without `/chat/completions`. |
| `MEDIA_MODEL` | `qwen3.5:4b` | Exact model ID used by both server and client. |
| `MEDIA_MAX_IMAGES` | `0` | Maximum pictures and frames per request. Leave at zero for text models. |
| `UPSTREAM_API_KEY` | empty | Bearer key for the model server. Leave empty to forward the client's `Authorization` header. |
| `UPSTREAM_API_KEY_HEADER` | `Authorization` | Header for that key. Set `api-key` for Azure OpenAI. |
| `GATEWAY_PORT` | `8090` | Free local port. Update the client URL to match. |
| `DOCLING_URL` | `http://docling:5001` | Your own Docling server URL, if applicable. |
| `ASR_PRESET` | Docling default | Speech preset configured on Docling. |

## Guides

- [Connect Ollama, vLLM, oMLX, llama.cpp or another engine](docs/engines.md)
- [Configure the gateway, URLs and authentication](docs/gateway.md)
- [Use a hosted OpenAI-compatible provider](docs/providers.md)
- [Troubleshoot a request](docs/troubleshooting.md)
- [Embed Mediaware in a Python or ASGI service](docs/python.md)
- [Upload once and let an agent read a page or time range](docs/staging.md)
- [Run the tests and reproduce the engine check](docs/testing.md)
