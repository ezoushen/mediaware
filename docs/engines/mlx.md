# MLX

[MLX](https://github.com/ml-explore/mlx-lm) runs on Apple silicon. Verified with `mlx_lm.server` 0.31.3 in the local inference check for text conversion; this server is text-only.

## Start the server

Set `MLX_MODEL` to a local MLX model directory:

```sh
mlx_lm.server --model "$MLX_MODEL" --host 127.0.0.1 --port 8080 \
  --chat-template-args '{"enable_thinking":false}'
```

The local check used the prepared model ID `default_model` in requests. Confirm the IDs listed by `curl -fsS http://127.0.0.1:8080/v1/models` for other versions.

## Connect the gateway

```sh
UPSTREAM=http://127.0.0.1:8080 MEDIA_MODEL=default_model MEDIA_MAX_IMAGES=0 \
  python -m llm_media_bridge.gateway
```

From Compose, replace `127.0.0.1` with `host.docker.internal`.

## Notes

- PDF, WAV and MP4 convert to text and timestamps with `MEDIA_MAX_IMAGES=0`.
- For images and video frames on Apple silicon, use [oMLX](omlx.md) or a vision-capable MLX server.
