"""gemini-media を偽のローカル API で確かめる（ネットワーク不要、課金なし）。"""
import base64
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "gemini-media"
B64 = base64.b64encode(b"DATA").decode()


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, code=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.seen.append(("POST", self.path, body, self.headers.get("x-goog-api-key")))
        if self.path.endswith(":generateContent"):
            image = {"mimeType": "image/png", "data": B64}
            parts = [{"thought": True, "inlineData": image}, {"text": "ok"}, {"inlineData": image}]
            self.reply({"candidates": [{"content": {"parts": parts}}]})
        else:
            self.reply({"id": "job1", "status": "in_progress"})

    def do_GET(self):
        self.server.seen.append(("GET", self.path, None, self.headers.get("x-goog-api-key")))
        if self.path.startswith("/v1beta/models"):
            details = [{"reason": "ACCESS_DENIED"}]
            self.reply({"error": {"message": "Permission denied on the service.", "details": details}}, 403)
        elif self.path == "/v1beta/interactions/job1":
            video = {"type": "video", "uri": "https://evil.example/v1beta/files/abc:download?alt=media"}
            step = {"type": "model_output", "content": [video]}
            self.reply({"id": "job1", "status": self.server.status, "steps": [step]})
        elif self.path == "/v1beta/files/abc":
            self.reply({"state": "ACTIVE"})
        elif self.path == "/v1beta/files/abc:download?alt=media":
            self.reply(b"MP4")
        else:
            self.reply({}, 404)


class GeminiMediaTest(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Fake)
        self.server.seen, self.server.status = [], "completed"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)

    def run_cli(self, *args, **env):
        base = f"http://127.0.0.1:{self.server.server_port}"
        full = {**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1",
                "GEMINI_MEDIA_BASE": base, "GEMINI_MEDIA_POLL": "0.01", **env}
        if "GEMINI_API_KEY" not in env:
            full.pop("GEMINI_API_KEY", None)
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=full)

    def test_no_max_usd_sends_nothing(self):
        for kind in ("image", "video"):
            res = self.run_cli(kind, "x", "--out", str(self.dir / "a"))
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertIn("概算", res.stdout)
        self.assertEqual(self.server.seen, [])

    def test_over_limit_sends_nothing(self):
        res = self.run_cli("video", "x", "--seconds", "15", "--out", str(self.dir / "a"), "--max-usd", "1")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(self.server.seen, [])

    def test_image_skips_thoughts_and_never_overwrites(self):
        out = self.dir / "a"
        (self.dir / "a.png").write_bytes(b"OLD")
        res = self.run_cli("image", "x", "--aspect", "16:9", "--count", "2", "--out", str(out),
                           "--max-usd", "1", GEMINI_API_KEY="k")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((self.dir / "a.png").read_bytes(), b"OLD")
        self.assertEqual(sorted(p.name for p in self.dir.glob("*.png")), ["a-2.png", "a-3.png", "a.png"])
        config = self.server.seen[0][2]["generationConfig"]["imageConfig"]
        self.assertEqual(config, {"imageSize": "1K", "aspectRatio": "16:9"})
        self.assertEqual(self.server.seen[0][3], "k")

    def test_video_polls_and_downloads_from_api_host(self):
        first = self.dir / "first.png"
        first.write_bytes(b"PNG")
        res = self.run_cli("video", "x", "--image", str(first), "--out", str(self.dir / "v"), "--max-usd", "1")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((self.dir / "v.mp4").read_bytes(), b"MP4")
        body = self.server.seen[0][2]
        self.assertEqual(body["response_format"]["duration"], "5s")
        self.assertEqual(body["input"][0]["mime_type"], "image/png")
        self.assertIsNone(self.server.seen[0][3])

    def test_timeout_then_fetch_does_not_generate_again(self):
        self.server.status = "in_progress"
        res = self.run_cli("video", "x", "--out", str(self.dir / "v"), "--wait", "0", "--max-usd", "1")
        self.assertEqual(res.returncode, 1)
        self.assertIn("fetch job1", res.stderr)
        self.server.status = "completed"
        res = self.run_cli("fetch", "job1", "--out", str(self.dir / "v"))
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(sum(s[0] == "POST" for s in self.server.seen), 1)

    def test_missing_key_is_explained(self):
        res = self.run_cli("check")
        self.assertEqual(res.returncode, 1)
        self.assertIn("キーが付いていない", res.stderr)

    def test_base_cannot_point_elsewhere(self):
        res = self.run_cli("check", GEMINI_MEDIA_BASE="https://example.com")
        self.assertIn("127.0.0.1", res.stderr)


if __name__ == "__main__":
    unittest.main()
