# Ask about a file

Point your OpenAI client at `http://127.0.0.1:8090/v1`. The [gateway](../llm_media_bridge/gateway.py) exposes only JSON `POST /v1/chat/completions`. Use the engine directly for model discovery and native routes such as `/api/chat`.

## PDF

Install `httpx` with `python -m pip install httpx`. Save the example as `ask.py` beside a short, text-based `sample.pdf`. If page one mentions Lisbon as the only city, the expected answer is `Lisbon`.

```python
import base64
import os
from pathlib import Path

import httpx

pdf = base64.b64encode(Path("sample.pdf").read_bytes()).decode()
parts = [
    {"type": "file", "file": {"file_data": "data:application/pdf;base64," + pdf}},
    {"type": "text", "text": "Which city is named on page 1? Give just the answer."},
]
reply = httpx.post("http://127.0.0.1:8090/v1/chat/completions", timeout=90, json={
    "model": os.environ["MEDIA_MODEL"], "temperature": 0, "messages": [{"role": "user", "content": parts}],
})
print(reply.raise_for_status().json()["choices"][0]["message"]["content"])
```

Run the script from the directory containing the file. Match `MEDIA_MODEL` to the [gateway configuration](gateway.md).

```sh
MEDIA_MODEL=qwen3.5:4b python ask.py
```

## MP4

Choose a short clip with audible speech and a clear first frame. For a question about the picture, [enable vision on the gateway](gateway.md). In `ask.py`, replace the `pdf` and `parts` assignments with this code.

```python
video = base64.b64encode(Path("sample.mp4").read_bytes()).decode()
parts = [
    {"type": "video_url", "video_url": {"url": "data:video/mp4;base64," + video}},
    {"type": "text", "text": "What color fills the first frame? Give just the answer."},
]
```

To test speech with a text model, ask what the speaker said.

## WAV

Replace the `pdf` and `parts` assignments in `ask.py`. WAV uses bare base64.

```python
audio = base64.b64encode(Path("sample.wav").read_bytes()).decode()
parts = [
    {"type": "input_audio", "input_audio": {"format": "wav", "data": audio}},
    {"type": "text", "text": "What is the first word the speaker says?"},
]
```

## Input contract

Mediaware converts only `user` attachments. PDF and MP4 parts require a base64 data URI with the matching MIME type. Mediaware never fetches an attachment URL or opens a path supplied in a prompt.

Ordinary chat requests pass through. Tools and generation settings stay in the request. For streaming, send `"stream": true` and consume server-sent events. An interrupted stream can end before `[DONE]`.

- **PDF** text carries page numbers when the provider supplies them. A vision model can also see extracted pictures. The [bundled Docling server](../docker/docling_server.py) reads selectable text and embedded pictures. Scanned pages need an external Docling instance with OCR.
- **WAV and MP4** speech carries time ranges. The [Docling adapter](../llm_media_bridge/docling.py) requires a nonempty transcript even for video. Silent clips need a different provider policy.
- **Video frames** are sampled by Docling. Increasing the image limit does not change the sampling interval. Brief events between samples can be missed. The [live check](testing.md) explains how to test frame order.
