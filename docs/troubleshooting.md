# Troubleshoot a request

For Compose, run `docker compose ps` to check both services and `docker compose logs -f docling` to follow conversion. The first build can take several minutes. On the first WAV or MP4 request, Docling downloads Whisper Tiny. If conversion times out, retry after the download finishes.

| Symptom | What to check |
| --- | --- |
| HTTP 400 | Match the configured model ID and check the [attachment format](attachments.md), base64 and file signature. |
| HTTP 404 or 415 | Use `POST /v1/chat/completions` with a single `Content-Type: application/json` header. |
| HTTP 413 | The 16 MiB request limit includes base64 and history. [Stage a large file](staging.md) to avoid resending it. |
| HTTP 422 | Check for usable content and count all images across the conversation. Use a vision model for a message that also contains native images. |
| HTTP 502 or 504 | Check that the gateway can reach [Docling and the model server](gateway.md). Inline conversion has a 30-second deadline. A timeout stops waiting and can leave a provider job running. |
| Speech works but the model misses the scene | Check that Docling returned frames, the engine accepts images and `MEDIA_MAX_IMAGES` is positive. For Ollama Qwen3.5, the vision checks used `"reasoning_effort": "none"` in the request. |
