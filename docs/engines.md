# Connect an engine

Mediaware forwards rewritten Chat Completions requests to one OpenAI-compatible model server. Any engine that accepts `POST /v1/chat/completions` with text parts works. Vision also needs `image_url` parts with a base64 data URI. Text-only engines use `MEDIA_MAX_IMAGES=0`.

For settings common to every engine, see [gateway.md](gateway.md). For hosted API services, see [providers.md](providers.md).

## Engine matrix

**Verified** means the full media check or a local inference check passed with real model replies. **Documented** means the launch flags follow the engine's documentation and have not been run in this repository.

| Engine | Platform | `UPSTREAM` | `MEDIA_MODEL` | Vision | Status |
| --- | --- | --- | --- | --- | --- |
| [Ollama](engines/ollama.md) | macOS, Linux, Windows | `http://127.0.0.1:11434` | Served tag | `MEDIA_MAX_IMAGES=8` | Verified (0.40.22) |
| [vLLM](engines/vllm.md) | NVIDIA/AMD Linux; Apple silicon via Metal plugin | `http://127.0.0.1:8000` | `--served-model-name` value | `--limit-mm-per-prompt image=N`, `MEDIA_MAX_IMAGES=N` | Verified (0.35.0 Metal) |
| [llama.cpp](engines/llamacpp.md) | macOS, Linux, Windows | `http://127.0.0.1:8080` | `--alias` value | `--mmproj` projector | Verified (build 11960) |
| [MLX](engines/mlx.md) | Apple silicon | `http://127.0.0.1:8080` | `default_model` | Text only | Verified text (0.31.3) |
| [oMLX](engines/omlx.md) | Apple silicon (macOS 15+) | `http://127.0.0.1:8000` | From `/v1/models` | VLM, `MEDIA_MAX_IMAGES=8` | Documented |
| [LM Studio](engines/lmstudio.md) | macOS, Windows, Linux | `http://127.0.0.1:1234` | Loaded model ID | Vision model | Documented |
| [SGLang](engines/sglang.md) | NVIDIA/AMD Linux | `http://127.0.0.1:30000` | `--model-path` value | VLM model | Documented |
| [TGI](engines/tgi.md) | NVIDIA/AMD Linux | `http://127.0.0.1:8080` | `tgi` | VLM model | Documented |
| [TensorRT-LLM](engines/tensorrt-llm.md) | NVIDIA | `http://127.0.0.1:8000` | From `/v1/models` | Multimodal config | Documented |
| [TensorFold](engines/tensorfold.md) | Apple silicon | `http://127.0.0.1:8080` | `--name` value | `--vision --vision-max-images N` | Verified (1.4.3) |

## Any OpenAI-compatible server

Use this checklist when an engine has no page:

1. Start the server on loopback and list its model IDs from `/v1/models` (or the provider's documented endpoint).
2. Set `UPSTREAM` to the origin or API base URL and `MEDIA_MODEL` to the exact ID. See [upstream URL rules](gateway.md#upstream-url).
3. Send a plain text request through the gateway. If the server requires a key, set `UPSTREAM_API_KEY` and, when needed, `UPSTREAM_API_KEY_HEADER`.
4. For pictures and frames, start the server with image input enabled and set `MEDIA_MAX_IMAGES` to a positive value. Confirm that it accepts `image_url` with a `data:image/png;base64,` URI and multiple images per prompt.
5. Run the [live check](testing.md) against the engine to verify conversion, streaming and malformed-input errors.

If the server is not OpenAI-compatible, place an OpenAI-compatible proxy in front of it and point `UPSTREAM` at that proxy.
