# Mediaware

Ask Ollama, vLLM or TensorFold about a **PDF, WAV or MP4** through the OpenAI Chat Completions API.

By default, Mediaware sends the model page text and timestamped speech. Enable vision to include embedded pictures and sampled video frames.

## Run the gateway

Start Ollama on the host. From the repository root, use [Docker Compose](compose.yaml) to start Mediaware and Docling.

```sh
ollama pull qwen3.5:4b
docker compose up --build -d --wait
curl -fsS http://127.0.0.1:8090/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"model":"qwen3.5:4b","messages":[{"role":"user","content":"Which planet is known as the red planet? One word."}]}'
```

Look for **Mars** to confirm the model is reachable. Then [ask about a file](docs/attachments.md).

The gateway has no caller authentication. Keep it local at `http://127.0.0.1:8090/v1`. Run `docker compose down` to stop it.

## Guides

- [Configure Ollama, vLLM or TensorFold and enable vision](docs/gateway.md)
- [Troubleshoot a request](docs/troubleshooting.md)
- [Embed Mediaware in a Python or ASGI service](docs/python.md)
- [Upload once and let an agent read a page or time range](docs/staging.md)
- [Run the tests and reproduce the three-engine check](docs/testing.md)
