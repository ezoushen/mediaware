# Hosted providers

Any hosted service with an OpenAI-compatible Chat Completions API can sit behind the gateway. Mediaware converts PDF, WAV and MP4 into text and image parts before forwarding, so the provider needs no native PDF, audio or video support. Use `MEDIA_MAX_IMAGES=0` for text-only models, or a vision model with a positive `MEDIA_MAX_IMAGES` for pictures and sampled frames.

Keep the gateway on loopback and set the provider key either as `UPSTREAM_API_KEY` on the gateway or as the client's `Authorization` header. Never put a key in `UPSTREAM`. These configurations are documented, not run in this repository's checks.

| Provider | `UPSTREAM` | Notes |
| --- | --- | --- |
| OpenAI | `https://api.openai.com` | Origin gets `/v1/chat/completions`. |
| Google Gemini (OpenAI compatibility) | `https://generativelanguage.googleapis.com/v1beta/openai` | Base URL keeps its path and gets `/chat/completions`. |
| Mistral | `https://api.mistral.ai` | Origin gets `/v1/chat/completions`. |
| DeepSeek | `https://api.deepseek.com` | Origin gets `/v1/chat/completions`. |
| xAI | `https://api.x.ai` | Origin gets `/v1/chat/completions`. |
| Groq | `https://api.groq.com/openai/v1` | Base URL gets `/chat/completions`. |
| Together | `https://api.together.xyz/v1` | Base URL gets `/chat/completions`. |
| OpenRouter | `https://openrouter.ai/api/v1` | Base URL gets `/chat/completions`. Model IDs include the provider prefix. |
| Azure OpenAI | `https://<resource>.openai.azure.com/openai/deployments/<deployment>?api-version=<version>` | Set `UPSTREAM_API_KEY_HEADER=api-key`. Use the deployment name for `MEDIA_MODEL`. |

Set `MEDIA_MODEL` to the provider's exact model ID. List IDs with the provider's model endpoint, or use the ID from its documentation.

## Providers without OpenAI Chat Completions

Anthropic's native Messages API and cloud gateways such as Amazon Bedrock or Google Vertex AI do not expose this route directly for every model. Put an OpenAI-compatible proxy such as LiteLLM in front of them, then point `UPSTREAM` at the proxy's base URL and set `MEDIA_MODEL` to the proxy's model ID.

## Verify

Run the [live check](testing.md) or a plain chat request before enabling vision. Some providers restrict media or model features by account tier; check the response body for provider-specific errors. For a model without image input, keep `MEDIA_MAX_IMAGES=0`.
