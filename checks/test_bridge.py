import base64
import json
import unittest
from copy import deepcopy
from unittest.mock import Mock, patch

from llm_media_bridge import MediaBridge, MediaError, MediaPart, MediaResult
from llm_media_bridge.asgi import MediaMiddleware
from llm_media_bridge.docling import DoclingProvider


def encode(data):
    return base64.b64encode(data).decode()


pdf = b"%PDF-1.7\nfixture"
wav = b"RIFF\x08\x00\x00\x00WAVEfmt "
video = b"\x00\x00\x00\x18ftypmp42"
parts = [
    {"type": "file", "file": {"file_data": "data:application/pdf;base64," + encode(pdf)}},
    {"type": "input_audio", "input_audio": {"format": "wav", "data": encode(wav)}},
    {"type": "video_url", "video_url": {"url": "data:video/mp4;base64," + encode(video)}},
]
frame = MediaPart("image/png", b"test bytes", start_s=0)
transcript = MediaPart("text/plain", "example", start_s=0.2, end_s=1.5)


def request(content):
    return dict(model="test", stream=True, tools=[{"type": "function"}], messages=[
        {"role": "system", "content": "system rules"},
        {"role": "user", "content": content},
    ])


class Provider:
    def __init__(self):
        self.calls = []

    def submit(self, source, *, content_type):
        self.calls.append((content_type, source.read()))
        return content_type

    def read(self, media_id):
        return MediaResult("ready", {
            "application/pdf": (MediaPart("text/plain", "abstract", page=3),),
            "audio/wav": (transcript,),
            "video/mp4": (transcript, frame),
        }[media_id])


class ChatTests(unittest.IsolatedAsyncioTestCase):
    async def test_text_only_and_vision(self):
        body = request([{"type": "text", "text": "Compare"}] + parts)
        before = deepcopy(body)
        provider = Provider()
        result = await MediaBridge(provider).prepare(body)
        self.assertEqual(provider.calls, [("application/pdf", pdf), ("audio/wav", wav), ("video/mp4", video)])
        text = result["messages"][1]["content"]
        self.assertIsInstance(text, str)
        self.assertIn("[page 3] abstract", text)
        self.assertEqual(text.count("[0.2–1.5s] example"), 2)
        self.assertNotIn("base64", text)
        vision = await MediaBridge(provider, max_images=1).prepare(body)
        self.assertEqual(body, before)
        self.assertEqual(vision["tools"], body["tools"])
        self.assertEqual(vision["messages"][0], before["messages"][0])
        content = vision["messages"][1]["content"]
        self.assertEqual(content[0], before["messages"][1]["content"][0])
        self.assertEqual(content[-1]["image_url"]["url"], "data:image/png;base64," + encode(frame.data))

    async def test_plain_text_and_native_images_pass_through(self):
        provider = Provider()
        for content in ("hello", "media:A1", [{"type": "image_url", "image_url": {"url": "data:image/png;base64,YQ=="}}]):
            body = request(content)
            self.assertIs(await MediaBridge(provider).prepare(body), body)
        self.assertFalse(provider.calls)

    async def test_invalid_inputs_never_submitted(self):
        provider = Provider()
        for bad in [
            {"type": "video_url", "video_url": {"url": "https://example.invalid/v"}},
            {"type": "file", "file": {"file_data": "data:application/pdf;base64," + encode(wav)}},
            {"type": "input_audio", "input_audio": {"format": "wav", "data": "**"}},
        ]:
            with self.assertRaises(MediaError):
                await MediaBridge(provider).prepare(request([bad]))
        self.assertFalse(provider.calls)

    async def test_pending_reuses_job_and_errors_do_not_forward(self):
        provider = Provider()
        provider.read = Mock(side_effect=[MediaResult("pending"), MediaResult("ready", (transcript,))])
        await MediaBridge(provider).prepare(request([parts[1]]))
        self.assertEqual(len(provider.calls), 1)
        for result in [MediaResult("failed"), MediaResult("expired"), MediaResult("ready", (frame,))]:
            provider.read = Mock(return_value=result)
            with self.assertRaises(MediaError):
                await MediaBridge(provider).prepare(request([parts[1]]))
        provider.read = Mock(return_value=MediaResult("pending"))
        with self.assertRaises(MediaError) as exc:
            await MediaBridge(provider, timeout_s=0.02).prepare(request([parts[1]]))
        self.assertEqual(exc.exception.status, 504)

    async def test_image_budget_includes_history(self):
        body = request([parts[2]])
        body["messages"].insert(0, {"role": "user", "content": [{"type": "image_url"}]})
        with self.assertRaises(MediaError):
            await MediaBridge(Provider(), max_images=1).prepare(body)

    async def test_provider_errors_do_not_leak_through_chat(self):
        for operation in ("submit", "read"):
            provider = Provider()
            setattr(provider, operation, Mock(side_effect=OSError("private upstream data")))
            with self.assertRaises(MediaError) as error:
                await MediaBridge(provider).prepare(request([parts[0]]))
            self.assertEqual(error.exception.status, 502)
            self.assertNotIn("private", str(error.exception))


def fixture_resolver(scope, model):
    return MediaBridge(Provider(), max_images=2) if model == "test" else None


class MiddlewareTests(unittest.IsolatedAsyncioTestCase):
    async def test_shared_host_skips_native_route_before_buffering(self):
        forwarded = []

        async def host(scope, receive, send):
            forwarded.append(await receive())

        scope = dict(type="http", method="POST", path="/v1/chat/completions",
                     headers=[(b"content-type", b"application/json")])
        chunk = dict(type="http.request", body=b'{"messages":[' + b' ' * 50, more_body=True)

        async def receive():
            return chunk

        async def send(event):
            self.fail(f"Bridge intercepted native traffic: {event}")

        app = MediaMiddleware(host, resolve=fixture_resolver, max_body_bytes=20,
                              enabled=lambda scope: scope.get("media", False))
        await app(scope, receive, send)
        self.assertEqual(forwarded, [chunk])
        responses = []

        async def record(event):
            responses.append(event)

        await app(dict(scope, media=True), receive, record)
        self.assertEqual(responses[0]["status"], 413)
        self.assertEqual(forwarded, [chunk])

    async def send_request(self, body, *, path="/v1/chat/completions", limit=4096, enabled=True):
        import os

        raw = json.dumps(body, indent=2).encode()
        headers = [(b"content-type", b"application/json; charset=utf-8"),
                   (b"content-length", str(len(raw)).encode()), (b"x-test", b"abc")]
        scope = dict(type="http", method="POST", path=path, headers=headers)
        incoming = iter([dict(type="http.request", body=raw[:9], more_body=True),
                         dict(type="http.request", body=raw[9:]), dict(type="http.disconnect")])
        responses = []
        forwarded = []

        async def receive():
            return next(incoming)

        async def send(event):
            responses.append(event)

        async def host(scope, receive, send):
            chunk = await receive()
            data = chunk["body"]
            while chunk.get("more_body"):
                chunk = await receive()
                data += chunk["body"]
            self.assertEqual((await receive())["type"], "http.disconnect")
            self.assertEqual(dict(scope["headers"])[b"x-test"], b"abc")
            self.assertEqual(int(dict(scope["headers"])[b"content-length"]), len(data))
            forwarded.append(data)
            await send(dict(type="http.response.start", status=200, headers=[]))
            await send(dict(type="http.response.body", body=b"data: 1\n\n", more_body=True))
            await send(dict(type="http.response.body", body=b"data: [DONE]\n\n"))

        factory = __name__ + ":fixture_resolver" if enabled else ""
        with patch.dict(os.environ, LLM_MEDIA_BRIDGE_FACTORY=factory):
            app = MediaMiddleware(host, max_body_bytes=limit)
        await app(scope, receive, send)
        return raw, forwarded, responses

    async def test_rewrite_before_validation_and_stream_unchanged(self):
        original = request(parts)
        raw, forwarded, responses = await self.send_request(original)
        self.assertNotEqual(forwarded, [raw])
        body = json.loads(forwarded[0])
        self.assertTrue(body["stream"])
        self.assertEqual(body["tools"], original["tools"])
        self.assertEqual(body["messages"][1]["content"][-1]["type"], "image_url")
        self.assertEqual([e["body"] for e in responses[1:]], [b"data: 1\n\n", b"data: [DONE]\n\n"])

    async def test_opt_out_and_unrelated_traffic(self):
        for original, kwargs in [
            (request(parts), {"enabled": False}),
            (request(parts), {"path": "/v1/responses"}),
            (dict(request(parts), model="native"), {}),
            (request("ordinary"), {}),
        ]:
            raw, forwarded, _ = await self.send_request(original, **kwargs)
            self.assertEqual(forwarded, [raw])

    async def test_bad_or_oversized_request_stops_before_host(self):
        for original, kwargs, code in [
            (request([{"type": "video_url"}]), {}, 400),
            (request(parts), {"limit": 20}, 413),
        ]:
            _, forwarded, responses = await self.send_request(original, **kwargs)
            self.assertEqual(forwarded, [])
            self.assertEqual(responses[0]["status"], code)


class DoclingTests(unittest.TestCase):
    def provider(self, mime, document):
        client = Mock()
        client.post.return_value.json.return_value = {"task_id": "a1"}
        client.get.return_value.json.side_effect = [
            {"task_status": "success"},
            {"status": "success", "document": {"json_content": document}},
        ]
        provider = DoclingProvider(client)
        provider.submit(Mock(), content_type=mime)
        return provider

    def test_pdf_pages_and_request_scope(self):
        doc = {"texts": [{"text": "first", "prov": [{"page_no": 1}]},
                         {"text": "second", "prov": [{"page_no": 2}]}], "pictures": []}
        provider = self.provider("application/pdf", doc)
        self.assertEqual(provider.read("another-job").status, "expired")
        self.assertEqual(provider.read("a1", page=2).parts, (MediaPart("text/plain", "second", page=2),))
        self.assertEqual(len(provider.read("a1").parts), 2)

    def test_frames_without_requested_transcript_are_incomplete(self):
        provider = self.provider("video/mp4", {"texts": [], "pictures": [{"image": {}}]})
        self.assertEqual(provider.read("a1").status, "failed")

    def test_result_expiring_after_status_poll_is_expired(self):
        client = Mock()
        client.post.return_value.json.return_value = {"task_id": "a1"}
        poll = Mock(status_code=200)
        poll.json.return_value = {"task_status": "success"}
        expired = Mock(status_code=404)
        expired.raise_for_status.side_effect = OSError("HTTP 404")
        client.get.side_effect = [poll, expired]
        provider = DoclingProvider(client)
        job = provider.submit(Mock(), content_type="application/pdf")
        self.assertEqual(provider.read(job), MediaResult("expired"))

    def test_rejects_inapplicable_or_invalid_selections(self):
        doc = {"texts": [{"text": "example", "source": [{"start_time": 0, "end_time": 1}]}],
               "pictures": []}
        for mime, selection in [
            ("application/pdf", {"start_s": 0}),
            ("application/pdf", {"page": 0}),
            ("audio/wav", {"page": 1}),
            ("video/mp4", {"start_s": -1}),
            ("video/mp4", {"end_s": float("nan")}),
            ("video/mp4", {"start_s": 1, "end_s": 1}),
        ]:
            with self.subTest(mime=mime, selection=selection):
                result = self.provider(mime, doc).read("a1", **selection)
                self.assertEqual(result, MediaResult("failed"))
