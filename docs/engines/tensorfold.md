# TensorFold

[TensorFold](https://github.com/ashhart/TensorFold) serves MLX models on Apple silicon with an OpenAI-compatible API. Verified with TensorFold 1.4.3 on Apple silicon using the full media check.

## Start the server

Set `LFM3_VL` to a local vision model directory. `--name` sets the API model ID:

```sh
tensorfold-native serve "$LFM3_VL" --host 127.0.0.1 --port 8080 --name vision-tensorfold \
  --context 8192 --no-thinking --no-update-check --vision --vision-max-images 8
```

For a text-only model, omit `--vision` and use a text model directory:

```sh
tensorfold-native serve "$LFM3" --host 127.0.0.1 --port 8080 --name bridge-tensorfold \
  --context 8192 --no-thinking --no-update-check
```

## Connect the gateway

```sh
UPSTREAM=http://127.0.0.1:8080 MEDIA_MODEL=vision-tensorfold MEDIA_MAX_IMAGES=8 \
  python -m llm_media_bridge.gateway
```

From Compose, use `UPSTREAM=http://host.docker.internal:8080`. For the text model, set `MEDIA_MODEL=bridge-tensorfold` and `MEDIA_MAX_IMAGES=0`.

## Notes

- `--vision-max-images 8` must cover the images Mediaware sends; keep it at least `MEDIA_MAX_IMAGES`.
- The server on port 8080 serves one model process; stop the vision server before starting a text model on the same port.
