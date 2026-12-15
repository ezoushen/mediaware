# Build the native audio dependencies with GCC, then leave the compiler behind.
FROM python:3.12-bookworm AS docling-deps
COPY --from=ghcr.io/astral-sh/uv:0.11.21 /uv /usr/local/bin/uv
RUN --mount=type=cache,target=/root/.cache/uv uv venv /opt/docling \
    && uv pip install --python /opt/docling/bin/python --torch-backend cpu \
    'docling-serve==1.43.0' 'docling-jobkit==3.11.0' 'docling-slim[format-audio,format-video]==2.159.0'

FROM python:3.12-slim-bookworm AS docling
COPY --from=docling-deps /opt/docling /opt/docling
COPY --from=mwader/static-ffmpeg:8.0.1 /ffmpeg /ffprobe /usr/local/bin/
RUN useradd --create-home --uid 10001 docling
USER docling
WORKDIR /home/docling
RUN mkdir .cache
COPY docker/docling_server.py ./
ENV DOCLING_DEVICE=cpu DOCLING_SERVE_ENG_LOC_SHARE_MODELS=true
CMD ["/opt/docling/bin/python", "docling_server.py"]

FROM python:3.12-slim-bookworm AS gateway
WORKDIR /app
COPY pyproject.toml ./
COPY llm_media_bridge/*.py llm_media_bridge/
RUN python -m pip install --no-cache-dir '.[gateway]'
USER 10001:10001
ENV GATEWAY_HOST=0.0.0.0 PYTHONDONTWRITEBYTECODE=1
EXPOSE 8090
CMD ["python", "-m", "llm_media_bridge.gateway"]
