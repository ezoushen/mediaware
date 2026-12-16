# Test Mediaware

Run from the checkout in a virtual environment. The tests use fixtures and local HTTP listeners. They need no model downloads.

```sh
python -m pip install '.[gateway]' 'mcp==1.30.0'
python -m unittest discover -s checks
```

## Reproduce the engine check

The [live check](../checks/gateway_live.py) runs against one or more engines. It starts its own gateway, Docling and speech listeners. It tests native PDF extraction and local MLX Whisper. OCR and general model accuracy are outside its scope.

Use Apple silicon, Python 3.12, uv, FFmpeg with libx264 and the macOS Samantha voice. Export `ASR_MODEL` as the path to a local Breeze-ASR-25-mlx directory. Each target JSON file contains `origin` (an origin or base URL), `model`, and optional `max_images`, `api_key` and `api_key_header` (default `Authorization`). Start each engine from its page in the [engine matrix](engines.md). The documented references use Ollama 0.40.22, vLLM 0.35.0 with Metal and TensorFold 1.4.3.

To check text-only conversion, set `LFM` to the LFM2.5-1.2B-Instruct Q4_K_M GGUF file and `LFM3` to the LFM3-1.7B-MLX-4bit directory. Start vLLM with the [vLLM page](engines/vllm.md). With Ollama running, import the text model. Stop the TensorFold vision example before reusing port 8080 for its text model.

```sh
mkdir -p .scratch
printf 'FROM %s\nPARAMETER temperature 0\nPARAMETER num_ctx 8192\n' "$LFM" > .scratch/Modelfile
ollama create bridge-ollama:latest -f .scratch/Modelfile
tensorfold-native serve "$LFM3" --host 127.0.0.1 --port 8080 --name bridge-tensorfold \
  --context 8192 --no-thinking --no-update-check
```

In the test terminal, create one file per target. Pass only the files for engines you started. To test a separately installed wheel, set `GATEWAY_PYTHON` to the absolute path of its Python interpreter.

```sh
bash checks/setup.sh
uv pip install --python .scratch/venv/bin/python '.[gateway]' mcp==1.30.0 mlx-whisper==0.4.3 reportlab==5.1.3
echo '{"origin":"http://127.0.0.1:11434","model":"bridge-ollama:latest"}' > .scratch/ollama.json
echo '{"origin":"http://127.0.0.1:8080","model":"bridge-tensorfold"}' > .scratch/tensorfold.json
echo '{"origin":"http://127.0.0.1:8000","model":"bridge-vllm"}' > .scratch/vllm.json
echo '{"origin":"http://127.0.0.1:8000","model":"bridge-vllm","max_images":8}' > .scratch/vision.json
.scratch/venv/bin/python -u -m checks.gateway_live \
  .scratch/ollama.json .scratch/tensorfold.json .scratch/vllm.json .scratch/vision.json
```

Each target must answer Mars in ordinary chat, Lisbon and Juniper from different PDF pages, pineapple from WAV and MP4 speech, and banana from the second half of a longer WAV. The vision target must also identify the blue frame. The check requires completed streams and HTTP 400 for a malformed file. For an engine with an API key or a base URL path, add `"api_key"` (and `"api_key_header"` when it is not `Authorization`) or put the base URL in `origin`. See the [llama.cpp](engines/llamacpp.md) and [MLX](engines/mlx.md) pages for those engine setups.

## Check frame order

For video on Ollama and TensorFold, use the [vision settings](engines.md) and the [MP4 example](attachments.md). For a stronger check, create a 16-second clip that switches from red to blue at 8 seconds. Reverse the scenes without changing the audio. With frames sampled at 0 and 10 seconds, the answers should change from “red, blue” to “blue, red” while the transcript stays the same.
