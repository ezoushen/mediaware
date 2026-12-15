"""Apple silicon fixtures for checks.gateway_live."""

import os
import socket
import subprocess
import tempfile
import time
from contextlib import contextmanager
from threading import Thread

os.environ.update(
    DOCLING_DEVICE="cpu", DOCLING_SERVE_LOAD_MODELS_AT_BOOT="false",
    DOCLING_SERVE_ENG_KIND="local", DOCLING_SERVE_ENG_LOC_SHARE_MODELS="true",
    DOCLING_SERVE_ENABLE_REMOTE_SERVICES="true", HF_HUB_OFFLINE="1",
    DOCLING_SERVE_ALLOWED_ASR_PRESETS='["whisper_tiny","local"]',
)

import mlx_whisper
import uvicorn
from mlx_whisper.audio import load_audio
from docling.datamodel.pipeline_options import NativePdfPipelineOptions
from docling.datamodel.pipeline_options_asr_model import ApiAsrOptions
from docling.document_converter import PdfFormatOption
from docling.pipeline.native_pdf_pipeline import NativePdfPipeline
from docling_serve.app import create_app
from docling_serve.orchestrator_factory import get_async_orchestrator
from fastapi import FastAPI, UploadFile
from reportlab.pdfgen import canvas

from llm_media_bridge.ranges import RangePolicy


@contextmanager
def serve(app):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", loop="asyncio"))
        thread = Thread(target=server.run, kwargs={"sockets": [sock]})
        thread.start()
        try:
            deadline = time.monotonic() + 10
            while not server.started:
                assert thread.is_alive() and time.monotonic() < deadline
                time.sleep(0.05)
            yield f"http://127.0.0.1:{sock.getsockname()[1]}"
        finally:
            server.should_exit = True
            thread.join(10)
            assert not thread.is_alive()


def fixtures(work):
    pdf = canvas.Canvas(str(work / "fixture.pdf"))
    for text in ("The capital city is Lisbon.", "The project name is Juniper."):
        pdf.drawString(70, 760, text)
        pdf.showPage()
    pdf.save()
    subprocess.run(["say", "-v", "Samantha", "-o", "voice.aiff",
                    "The secret word is pineapple. The secret word is pineapple."], cwd=work, check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", "voice.aiff", "-ar", "16000", "-ac", "1", "fixture.wav"],
                   cwd=work, check=True)
    subprocess.run(["say", "-v", "Samantha", "-o", "second.aiff",
                    "The final word is banana. The final word is banana."], cwd=work, check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-i", "fixture.wav", "-i", "second.aiff", "-filter_complex",
                    "[0:a]apad=whole_dur=20[a];[1:a]apad=whole_dur=16[b];[a][b]concat=n=2:v=0:a=1",
                    "-ar", "16000", "-ac", "1", "long.wav"], cwd=work, check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=256x256:r=6:d=4",
                    "-i", "fixture.wav", "-c:v", "libx264", "-threads", "1", "-c:a", "aac", "fixture.mp4"],
                   cwd=work, check=True)


speech = FastAPI()
policy = RangePolicy(split_above_s=35, target_s=30.5, context_s=1)


@speech.post("/asr")
def transcribe(file: UploadFile):
    with tempfile.NamedTemporaryFile(suffix=".wav") as wav:
        wav.write(file.file.read())
        wav.flush()
        audio = load_audio(wav.name)
    ranges = policy.plan(len(audio) / 16000)
    print("ASR ranges", ranges)
    segments = []
    for part in ranges:
        clip = audio[round(part.left * 16000):round(part.right * 16000)]
        result = mlx_whisper.transcribe(clip, path_or_hf_repo=os.environ["ASR_MODEL"],
                                        language="en", temperature=0.0, word_timestamps=True)
        for segment in result["segments"]:
            words = [w for w in segment["words"]
                     if part.start <= part.left + (w["start"] + w["end"]) / 2 < part.end]
            if words:
                segments.append({"text": "".join(w["word"] for w in words),
                                 "start": round(part.left + words[0]["start"], 3),
                                 "end": round(part.left + words[-1]["end"], 3)})
    print("ASR", segments)
    return {"text": " ".join(s["text"] for s in segments), "segments": segments}
