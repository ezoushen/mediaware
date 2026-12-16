"""Run the installed gateway against real local Chat Completions engines."""

import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import httpx

from checks.live import (ApiAsrOptions, NativePdfPipeline, NativePdfPipelineOptions, PdfFormatOption,
                         create_app, fixtures, get_async_orchestrator, serve, speech)


@contextmanager
def gateway(work, origin, model, docling, images, api_key=None, api_key_header=None):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = dict(os.environ, UPSTREAM=origin, MEDIA_MODEL=model, DOCLING_URL=docling,
               MEDIA_MAX_IMAGES=str(images), ASR_PRESET="local", GATEWAY_PORT=str(port))
    env.pop("UPSTREAM_API_KEY", None)
    env.pop("UPSTREAM_API_KEY_HEADER", None)
    if api_key:
        env["UPSTREAM_API_KEY"] = api_key
    if api_key_header:
        env["UPSTREAM_API_KEY_HEADER"] = api_key_header
    env.pop("PYTHONPATH", None)
    python = os.environ.get("GATEWAY_PYTHON", sys.executable)
    with subprocess.Popen([python, "-m", "llm_media_bridge.gateway"], env=env, cwd=work) as proc:
        try:
            with httpx.Client(base_url=f"http://127.0.0.1:{port}", trust_env=False, timeout=90) as client:
                deadline = time.monotonic() + 15
                while proc.poll() is None and time.monotonic() < deadline:
                    try:
                        if client.get("/").status_code == 404:
                            break
                    except httpx.ConnectError:
                        time.sleep(0.1)
                else:
                    raise RuntimeError("Gateway did not start")
                yield client
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


def exercise(client, model, work, images):
    path = "/v1/chat/completions"

    def ask(question, expected, part=None, stream=True):
        prompt = question + " Give just the answer."
        content = [part, {"type": "text", "text": prompt}] if part else prompt
        body = dict(model=model, messages=[dict(role="user", content=content)],
                    temperature=0, max_tokens=256, stream=stream)
        with client.stream("POST", path, json=body) as reply:
            if reply.status_code != 200:
                raise RuntimeError(reply.status_code, reply.read()[:500])
            if stream:
                assert reply.headers["content-type"].startswith("text/event-stream")
                lines = [line[5:].strip() for line in reply.iter_lines() if line.startswith("data:")]
                assert lines and lines[-1] == "[DONE]", lines[-2:]
                answer = "".join(choice["delta"].get("content") or ""
                                 for line in lines[:-1] for choice in json.loads(line)["choices"])
            else:
                answer = json.loads(reply.read())["choices"][0]["message"]["content"]
        print("SSE" if stream else "JSON", model, part["type"] if part else "plain", question, repr(answer))
        assert answer.lower().strip(" .\n*") == expected

    def data(filename):
        return base64.b64encode((work / filename).read_bytes()).decode()

    pdf = {"type": "file", "file": {"file_data": "data:application/pdf;base64," + data("fixture.pdf")}}
    wav = {"type": "input_audio", "input_audio": {"format": "wav", "data": data("fixture.wav")}}
    mp4 = {"type": "video_url", "video_url": {"url": "data:video/mp4;base64," + data("fixture.mp4")}}
    ask("The destination is Mars. What is the destination?", "mars", stream=False)
    ask("What is the project name on page 2?", "juniper", pdf)
    ask("Which city is named on page 1?", "lisbon", pdf, stream=False)
    ask("What is the spoken secret word?", "pineapple", wav)
    ask("What is the spoken secret word?", "pineapple", mp4)
    long_wav = {"type": "input_audio", "input_audio": {"format": "wav", "data": data("long.wav")}}
    ask("What is the final word in the second half?", "banana", long_wav)
    if images:
        ask("What color fills the video frame?", "blue", mp4)
    bad = dict(model=model, messages=[dict(role="user", content=[{"type": "file", "file": {}}])])
    error = client.post(path, json=bad)
    assert error.status_code == 400 and error.json()["error"]["type"] == "media_error"
    print("REJECT", model, error.status_code)


def models_url(origin):
    base = httpx.URL(origin)
    prefix = base.path.rstrip("/") or "/v1"
    return base.copy_with(path=prefix + "/models")


def auth_headers(target):
    api_key = target.get("api_key")
    if not api_key:
        return {}
    header = target.get("api_key_header", "Authorization")
    value = api_key
    if header.lower() == "authorization" and " " not in api_key.strip():
        value = f"Bearer {api_key}"
    return {header: value}


def main():
    targets = [json.loads(Path(name).read_text()) for name in sys.argv[1:]]
    if not targets:
        raise SystemExit("Pass a JSON file with origin, model and optional max_images, api_key for each engine")
    with tempfile.TemporaryDirectory() as tmp, serve(speech) as url:
        work = Path(tmp)
        fixtures(work)
        manager = get_async_orchestrator().cm
        manager.get_pdf_pipeline_opts = lambda request: PdfFormatOption(
            pipeline_cls=NativePdfPipeline, pipeline_options=NativePdfPipelineOptions(enable_remote_services=True))
        manager.asr_preset_registry["local"] = {
            "source": "custom", "options": ApiAsrOptions(url=url + "/asr", timeout=60)}
        with serve(create_app()) as docling:
            for target in targets:
                origin, model = target["origin"], target["model"]
                images = target.get("max_images", 0)
                models = httpx.get(models_url(origin), headers=auth_headers(target),
                                   trust_env=False).raise_for_status().json()
                assert any(entry["id"] == model for entry in models["data"])
                print("ENGINE", origin, model, "max_images", images)
                with gateway(work, origin, model, docling, images,
                             api_key=target.get("api_key"),
                             api_key_header=target.get("api_key_header")) as client:
                    exercise(client, model, work, images)


if __name__ == "__main__":
    main()
