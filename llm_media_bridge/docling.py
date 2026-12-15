"""Whole-file Docling Serve adapter. Scope each instance to one authorized request or conversation."""

import base64
from math import isfinite

from .provider import MediaPart, MediaResult

_EXTENSIONS = {"application/pdf": "pdf", "audio/wav": "wav", "video/mp4": "mp4"}


class DoclingProvider:
    def __init__(self, client, *, asr_preset=None):
        self.client = client
        self.asr_preset = asr_preset
        self._jobs = {}

    def submit(self, source, *, content_type):
        ext = _EXTENSIONS[content_type]
        options = {"to_formats": "json", "image_export_mode": "embedded"}
        if self.asr_preset and ext != "pdf":
            options["asr_preset"] = self.asr_preset
        response = self.client.post(
            "/v1/convert/file/async",
            files={"files": (f"upload.{ext}", source, content_type)},
            data=options,
        )
        response.raise_for_status()
        job = response.json()["task_id"]
        self._jobs[job] = (ext, None)
        return job

    def read(self, media_id, *, start_s=None, end_s=None, page=None):
        if media_id not in self._jobs:
            return MediaResult("expired")
        ext, doc = self._jobs[media_id]
        if page is not None and (ext != "pdf" or page < 1):
            return MediaResult("failed")
        if start_s is not None or end_s is not None:
            start = 0 if start_s is None else start_s
            if (ext == "pdf" or not isfinite(start) or start < 0
                    or (end_s is not None and (not isfinite(end_s) or end_s <= start))):
                return MediaResult("failed")
        if doc is None:
            response = self.client.get(f"/v1/status/poll/{media_id}")
            if response.status_code == 404:
                return MediaResult("expired")
            response.raise_for_status()
            status = response.json()["task_status"]
            if status in ("pending", "started"):
                return MediaResult("pending")
            if status != "success":
                return MediaResult("failed")
            response = self.client.get(f"/v1/result/{media_id}")
            if response.status_code == 404:
                return MediaResult("expired")
            response.raise_for_status()
            result = response.json()
            if result["status"] != "success":
                return MediaResult("failed")
            doc = result["document"]["json_content"]
            # In speech mode a successful video conversion can still lack the transcript.
            if ext != "pdf" and not any(t["text"].strip() for t in doc["texts"]):
                return MediaResult("failed")
            self._jobs[media_id] = (ext, doc)

        parts = []
        for item in doc["texts"] + doc["pictures"]:
            if ext == "pdf":
                number = item["prov"][0]["page_no"] if item.get("prov") else None
                if page is not None and number != page:
                    continue
                start = end = None
            else:
                number = None
                stamp = item["source"][0]
                start = stamp["start_time"]
                end = stamp["end_time"] if "text" in item else None
                if start_s is not None and (end <= start_s if end is not None else start < start_s):
                    continue
                if end_s is not None and start >= end_s:
                    continue
            if "text" in item:
                parts.append(MediaPart("text/plain", item["text"], start, end, number))
            elif item.get("image"):
                header, encoded = item["image"]["uri"].split(",", 1)
                if header not in ("data:image/png;base64", "data:image/jpeg;base64"):
                    return MediaResult("failed")
                image = base64.b64decode(encoded, validate=True)
                parts.append(MediaPart(header[5:-7], image, start, page=number))
        return MediaResult("ready", tuple(parts))
