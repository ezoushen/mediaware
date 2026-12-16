"""HTTP contracts for the optional single-model gateway."""

import asyncio
import json
import os
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import find_spec
from threading import Event, Thread
from unittest.mock import patch

if not all(find_spec(name) for name in ("httpx", "starlette", "uvicorn")):
    raise unittest.SkipTest("Install the gateway extra to run HTTP checks")

import httpx

from checks.test_bridge import Provider, parts, request
from llm_media_bridge.gateway import create_app, main


class LauncherTests(unittest.TestCase):
    def test_loopback_default_and_container_binding(self):
        env = dict(DOCLING_URL="http://docling:5001", UPSTREAM="http://engine:8000", MEDIA_MODEL="test")
        with (patch.dict(os.environ, env, clear=True), patch("uvicorn.run") as run,
              patch("llm_media_bridge.gateway.create_app") as create):
            main()
            self.assertEqual(run.call_args.kwargs, {"host": "127.0.0.1", "port": 8090})
            self.assertIsNone(create.call_args.kwargs["api_key"])
            self.assertEqual(create.call_args.kwargs["api_key_header"], "Authorization")
            os.environ.update(GATEWAY_HOST="0.0.0.0", GATEWAY_PORT="9000",
                              UPSTREAM_API_KEY="secret", UPSTREAM_API_KEY_HEADER="api-key")
            main()
            self.assertEqual(run.call_args.kwargs, {"host": "0.0.0.0", "port": 9000})
            self.assertEqual(create.call_args.kwargs["api_key"], "secret")
            self.assertEqual(create.call_args.kwargs["api_key_header"], "api-key")


class GatewayTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.calls = []
        self.provider = Provider()
        calls = self.calls
        first = Event()

        class Engine(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_POST(self):
                body = self.rfile.read(int(self.headers["content-length"]))
                calls.append((self.path, self.headers, body))
                msg = json.loads(body)["messages"][-1]["content"]
                if msg == "busy":
                    self.send_response(429)
                    self.send_header("content-type", "application/json")
                    self.send_header("retry-after", "9")
                    self.send_header("set-cookie", "session=private")
                    self.end_headers()
                    self.wfile.write(b'{"error":{"message":"busy"}}')
                    return
                self.send_response(200)
                self.send_header("content-type", "text/event-stream")
                self.end_headers()
                self.wfile.write(b'data: {"token":1}\n\n')
                if msg != "wait" or first.wait(2):
                    self.wfile.write(b'data: [DONE]\n\n')

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Engine)
        thread = Thread(target=self.server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        self.app = create_app(upstream=self.origin, model="test", provider_factory=lambda: self.provider)
        self.first = first
        self.client = await self.enterAsyncContext(httpx.AsyncClient(
            transport=httpx.ASGITransport(app=self.app), base_url="http://gateway"))

    async def test_media_and_stream(self):
        body = request([parts[0]])
        response = await self.client.post("/v1/chat/completions", json=body,
                                          headers={"authorization": "Bearer fixture", "cookie": "private=1"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["content-type"], "text/event-stream")
        self.assertEqual(response.content, b'data: {"token":1}\n\ndata: [DONE]\n\n')
        (path, headers, raw), = self.calls
        self.assertEqual(path, "/v1/chat/completions")
        self.assertEqual(headers["authorization"], "Bearer fixture")
        self.assertNotIn("cookie", headers)
        body["messages"][1]["content"] = "[page 3] abstract"
        self.assertEqual(json.loads(raw), body)

    async def test_validate_before_forwarding(self):
        path = "/v1/chat/completions"
        samples = [
            ("/api/chat", {"json": request(parts)}, 404),
            (path, {"content": "wrong type"}, 415),
            (path, {"content": b"{", "headers": {"content-type": "application/json"}}, 400),
            (path, {"json": {"messages": []}}, 400),
            (path, {"json": dict(request(parts), model="other")}, 400),
            (path, {"json": request([{"type": "file", "file": {}}])}, 400),
        ]
        for route, options, status in samples:
            with self.subTest(route=route, expected=status):
                response = await self.client.post(route, **options)
                self.assertEqual(response.status_code, status)
                self.assertIsInstance(response.json()["error"]["message"], str)
        self.assertEqual(self.provider.calls, [])
        self.assertEqual(self.calls, [])

    async def test_unavailable_upstream(self):
        self.server.shutdown()
        self.server.server_close()
        response = await self.client.post("/v1/chat/completions", json=request("Hello"))
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"]["message"], "Model server unavailable")

    async def test_configuration(self):
        for settings in ({"max_images": -1}, {"model": ""}, {"upstream": "http://engine#fragment"},
                         {"upstream": "http://user:pass@engine"}, {"upstream": "engine"},
                         {"api_key": "secret", "api_key_header": ""},
                         {"api_key": "secret", "api_key_header": "Bad\r\nHeader"}):
            with self.subTest(settings=settings), self.assertRaises(ValueError):
                create_app(**{"upstream": self.origin, "model": "test",
                              "provider_factory": Provider, **settings})

    async def test_base_url_paths_and_query(self):
        cases = [
            (self.origin, "/v1/chat/completions"),
            (self.origin + "/", "/v1/chat/completions"),
            (self.origin + "/v1", "/v1/chat/completions"),
            (self.origin + "/v1/", "/v1/chat/completions"),
            (self.origin + "/v1beta/openai", "/v1beta/openai/chat/completions"),
            (self.origin + "/openai/deployments/d?api-version=2024-10-21",
             "/openai/deployments/d/chat/completions?api-version=2024-10-21"),
        ]
        for upstream, expected in cases:
            with self.subTest(upstream=upstream):
                self.calls.clear()
                app = create_app(upstream=upstream, model="test", provider_factory=lambda: self.provider)
                async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                             base_url="http://gateway") as client:
                    response = await client.post("/v1/chat/completions", json=request("Hello"))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.calls[0][0], expected)

    async def test_upstream_auth(self):
        async def send(settings, headers):
            self.calls.clear()
            app = create_app(upstream=self.origin, model="test",
                             provider_factory=lambda: self.provider, **settings)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                         base_url="http://gateway") as client:
                response = await client.post("/v1/chat/completions", json=request("Hello"), headers=headers)
            self.assertEqual(response.status_code, 200)
            return self.calls[0][1]

        headers = await send({}, {"authorization": "Bearer client"})
        self.assertEqual(headers["authorization"], "Bearer client")
        headers = await send({"api_key": "server-secret"}, {"authorization": "Bearer client"})
        self.assertEqual(headers["authorization"], "Bearer server-secret")
        headers = await send({"api_key": "Bearer already"}, {})
        self.assertEqual(headers["authorization"], "Bearer already")
        headers = await send({"api_key": "azure-key", "api_key_header": "api-key"},
                             {"authorization": "Bearer client"})
        self.assertEqual(headers["api-key"], "azure-key")
        self.assertNotIn("authorization", headers)

    async def test_ambiguous_content_type_never_forwards_raw_media(self):
        headers = [("content-type", "application/json"), ("content-type", "text/plain")]
        for values in (headers, headers[::-1]):
            response = await self.client.post("/v1/chat/completions", headers=values, json=request(parts))
            self.assertEqual(response.status_code, 415)
        self.assertEqual(self.calls, [])
        self.assertEqual(self.provider.calls, [])

    async def test_first_event_delivered_while_engine_is_still_generating(self):
        scope = {"type": "http", "method": "POST", "path": "/v1/chat/completions",
                 "asgi": {"spec_version": "2.4"}, "headers": [(b"content-type", b"application/json")]}
        chunks = []
        incoming = asyncio.Queue()
        incoming.put_nowait({"type": "http.request", "body": json.dumps(request("wait")).encode()})

        async def send(event):
            if chunk := event.get("body"):
                chunks.append(chunk)
                if b"".join(chunks) == b'data: {"token":1}\n\n':
                    self.first.set()

        await self.app(scope, incoming.get, send)
        self.assertEqual(b"".join(chunks), b'data: {"token":1}\n\ndata: [DONE]\n\n')

    async def test_plain_chat_preserves_upstream_failure(self):
        raw = json.dumps(dict(request("busy"), stream=False), indent=2).encode()
        response = await self.client.post("/v1/chat/completions", content=raw,
                                          headers={"content-type": "application/json"})
        self.assertEqual(self.calls[0][2], raw)
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers["retry-after"], "9")
        self.assertNotIn("set-cookie", response.headers)
        self.assertEqual(response.json(), {"error": {"message": "busy"}})
        self.assertEqual(self.provider.calls, [])

    async def test_asgi_lifespan(self):
        events = iter(["lifespan.startup", "lifespan.shutdown"])
        messages = []

        async def receive():
            return {"type": next(events)}

        async def send(event):
            messages.append(event["type"])

        await self.app({"type": "lifespan", "state": {}}, receive, send)
        self.assertEqual(messages, ["lifespan.startup.complete", "lifespan.shutdown.complete"])
