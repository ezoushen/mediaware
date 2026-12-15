"""Optional HTTP/MCP checks with the official Python MCP SDK."""

import base64
import json
import unittest
from importlib.util import find_spec

if find_spec("mcp") is None:
    raise unittest.SkipTest("Install the MCP SDK to run the staged example checks")

from starlette.testclient import TestClient

from examples.staged import media_app
from llm_media_bridge import MediaPart, MediaResult
from checks.test_bridge import Provider, video


class StagedTests(unittest.TestCase):
    def setUp(self):
        self.providers = {"alice": Provider(), "bob": Provider()}
        app = media_app(lambda scope: self.providers.get(scope.get("actor")),
                        max_upload_bytes=32, max_output_bytes=1024, wait_s=0)

        async def authenticated(scope, receive, send):
            if scope["type"] == "http":
                scope["actor"] = dict(scope["headers"]).get(b"x-test-actor", b"").decode()
            await app(scope, receive, send)

        self.client = self.enterContext(TestClient(authenticated, base_url="http://127.0.0.1:9876"))

    def upload(self, data=video, actor="alice"):
        return self.client.post("/media", content=data,
                                headers={"content-type": "video/mp4", "x-test-actor": actor})

    def read(self, media_id, actor="alice", **selection):
        response = self.client.post("/mcp", headers={
            "accept": "application/json, text/event-stream", "x-test-actor": actor,
        }, json={"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                 "params": {"name": "media_read", "arguments": {"id": media_id, **selection}}})
        response.raise_for_status()
        return response.json()["result"]["content"]

    def test_upload_checked_before_submission(self):
        self.assertEqual(self.upload(actor="").status_code, 403)
        self.assertEqual(self.upload(b"invalid").status_code, 400)
        self.assertEqual(self.upload(video * 4).status_code, 413)
        self.assertFalse(self.providers["alice"].calls)
        response = self.upload()
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json(), {"id": "video/mp4"})
        self.assertEqual(self.providers["alice"].calls, [("video/mp4", video)])

    def test_scoped_pending_and_repeat_read(self):
        media_id = self.upload().json()["id"]
        results = iter([MediaResult("pending"), MediaResult("ready", (
            MediaPart("text/plain", "sample", 1, 2), MediaPart("image/png", b"frame", 1),
        ))])

        def read(job, **selection):
            self.assertEqual(job, media_id)
            self.assertEqual(selection, dict(start_s=1, end_s=2, page=None))
            return next(results)

        self.providers["alice"].read = read
        self.providers["bob"].read = lambda job, **kw: MediaResult("expired")
        self.assertEqual(json.loads(self.read(media_id, actor="bob")[0]["text"]), {"status": "expired"})
        early = self.read(media_id, start_s=1, end_s=2)
        self.assertEqual(json.loads(early[0]["text"]), {"status": "pending", "retry_after_s": 1})
        ready = self.read(media_id, start_s=1, end_s=2)
        self.assertEqual(json.loads(ready[0]["text"]), {"status": "ready", "coverage": "partial"})
        self.assertEqual(ready[1]["text"], "[1–2s] sample")
        self.assertEqual(ready[2]["text"], "[1s]")
        self.assertEqual(ready[3]["mimeType"], "image/png")
        self.assertEqual(base64.b64decode(ready[3]["data"]), b"frame")
        self.assertEqual(len(self.providers["alice"].calls), 1)
        del self.providers["alice"]
        self.assertEqual(json.loads(self.read(media_id)[0]["text"]), {"status": "expired"})

    def test_over_budget_evidence_requests_a_smaller_selection(self):
        media_id = self.upload().json()["id"]
        for item in (MediaPart("text/plain", "範" * 400), MediaPart("image/png", b"x" * 800)):
            self.providers["alice"].read = lambda job, **kw: MediaResult("ready", (item,))
            result = self.read(media_id)
            self.assertEqual(len(result), 1)
            self.assertEqual(json.loads(result[0]["text"]), {"status": "too_large"})

    def test_revocation_during_read_suppresses_evidence(self):
        media_id = self.upload().json()["id"]

        def revoke(job, **selection):
            del self.providers["alice"]
            return MediaResult("ready", (MediaPart("text/plain", "private"),))

        self.providers["alice"].read = revoke
        result = self.read(media_id)
        self.assertEqual(len(result), 1)
        self.assertEqual(json.loads(result[0]["text"]), {"status": "expired"})
