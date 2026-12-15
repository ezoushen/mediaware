#!/usr/bin/env bash
# Install the live gateway test dependencies. No models or media.
set -eu
cd "$(dirname "$0")/.."
export TMPDIR="$PWD/.scratch/tmp" UV_CACHE_DIR="$PWD/.scratch/uv" UV_PYTHON_DOWNLOADS=never
mkdir -p "$TMPDIR"
export VIRTUAL_ENV="$PWD/.scratch/venv"
if [[ ! -x "$VIRTUAL_ENV/bin/python" ]]; then uv venv --python 3.12 "$VIRTUAL_ENV"; fi
# Install only the test import set. Skip the standard OCR bundle and inline ASR.
uv pip install --no-deps docling-serve==1.43.0 docling-jobkit==3.11.0
uv pip install docling-slim==2.159.0 'docling-core[chunking]==2.109.0' docling-parse==7.29.1 \
  'ray[serve]==2.61.0' 'uvicorn[standard]<1' fastapi==0.168.1 python-multipart scalar-fastapi \
  'rq==2.12.0' 'redis==7.4.1' fakeredis==2.41.0 msgpack zstandard python-json-logger \
  opentelemetry-instrumentation-fastapi opentelemetry-exporter-prometheus opentelemetry-exporter-otlp \
  torch==2.15.0 torchvision==0.29.2 transformers==5.27.1 'accelerate<2' \
  pypdfium2 httpx 'pandas<3' 'typer<0.28' boto3 marko openpyxl python-docx python-pptx \
  beautifulsoup4 python-oxmsg mail-parser pylatexenc soundfile rtree polyfactory scipy websockets
