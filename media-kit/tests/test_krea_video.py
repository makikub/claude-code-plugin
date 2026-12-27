"""krea-video のテスト。偽の API サーバーを相手にし、外へは何も送らない。"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "krea-video"
GENERATE = "/generate/video/kling/kling-4-5-preview"


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, body, code=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        raw = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.seen.append((self.path, raw, self.headers.get("Authorization")))
        if self.path == "/assets":
            self.reply({"image_url": f"https://x.krea.ai/{len(self.server.seen)}.png"})
        else:
            self.reply({"job_id": "job1"} if self.server.code == 200 else {}, self.server.code)

    def do_GET(self):
        self.server.seen.append((self.path, None, self.headers.get("Authorization")))
        if self.path.startswith("/jobs/0000"):
            self.reply({}, self.server.code)
        elif self.path == "/jobs/job1":
            self.reply({"status": self.server.status, "result": {"urls": [self.server.url]}})
        else:
            self.reply(b"MP4")


class KreaVideoTest(unittest.TestCase):
    def setUp(self):
        self.server = HTTPServer(("127.0.0.1", 0), Fake)
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.server.seen, self.server.status, self.server.code = [], "completed", 200
        self.server.url = self.base + "/v.mp4"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.out = str(self.dir / "v")
        self.img = self.dir / "a.png"
        self.img.write_bytes(b"PNGDATA")

    def run_cli(self, *args, **env):
        full = {**os.environ, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1",
                "KREA_BASE": self.base, "KREA_POLL": "0.01", **env}
        return subprocess.run([sys.executable, str(SCRIPT), *args], capture_output=True, text=True, env=full)

    def generated(self):
        return [json.loads(raw) for path, raw, _ in self.server.seen if path == GENERATE]

    def test_no_or_low_limit_sends_nothing(self):
        res = self.run_cli("draft", "x", "--seconds", "30", "--out", self.out)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("$1.58", res.stdout)
        res = self.run_cli("finalize", "job0", "--seconds", "30", "--out", self.out, "--max-usd", "5")
        self.assertEqual(res.returncode, 1)
        self.assertIn("$5.90", res.stdout)
        self.assertEqual(self.server.seen, [])

    def test_draft_uploads_first_frame_and_saves(self):
        prompt = self.dir / "p.md"
        prompt.write_text("九つのカット\n", encoding="utf-8")
        (self.dir / "v.mp4").write_bytes(b"OLD")
        res = self.run_cli("draft", "--prompt-file", str(prompt), "--image", str(self.img), "--seconds", "30",
                           "--out", self.out, "--max-usd", "2", KREA_API_KEY="k")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.generated(), [{
            "prompt": "九つのカット", "duration": 30, "resolution": "480p", "aspect_ratio": "16:9",
            "start_image": "https://x.krea.ai/1.png"}])
        self.assertIn(b"PNGDATA", self.server.seen[0][1])
        self.assertEqual(self.server.seen[0][2], "Bearer k")
        self.assertEqual((self.dir / "v.mp4").read_bytes(), b"OLD")
        self.assertEqual((self.dir / "v-2.mp4").read_bytes(), b"MP4")
        self.assertEqual(self.server.seen[-1][0], "/v.mp4")
        self.assertIsNone(self.server.seen[-1][2])

    def test_references_cannot_mix_with_frames(self):
        res = self.run_cli("draft", "x", "--ref", str(self.img), "--image", str(self.img), "--seconds", "5",
                           "--out", self.out, "--max-usd", "1")
        self.assertEqual(res.returncode, 1)
        self.assertEqual(self.server.seen, [])

    def test_finalize_uses_draft(self):
        res = self.run_cli("finalize", "job0", "--seconds", "30", "--out", self.out, "--max-usd", "6")
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.generated(), [{"draft_job_id": "job0", "duration": 30, "resolution": "1080p"}])

    def test_upscale_sends_draft_video_without_interpolation(self):
        res = self.run_cli("upscale", "job1", "--seconds", "30", "--aspect", "9:16", "--out", self.out)
        self.assertIn("$0.40", res.stdout)
        self.assertEqual(self.server.seen, [])
        res = self.run_cli("upscale", "job1", "--seconds", "30", "--aspect", "9:16", "--out", self.out, "--max-usd", "0.5")
        self.assertEqual(res.returncode, 0, res.stderr)
        sent = [json.loads(raw) for path, raw, _ in self.server.seen if path == "/generate/enhance/topaz/video-upscale"]
        self.assertEqual(sent, [{"video_url": self.server.url, "target_width": 1080, "target_height": 1920,
                                 "crop_to_fit": True, "frame_interpolation": False, "video_output_preset": "h264-high"}])

    def test_timeout_then_fetch_does_not_generate_again(self):
        self.server.status = "processing"
        res = self.run_cli("draft", "x", "--seconds", "5", "--out", self.out, "--wait", "0", "--max-usd", "1")
        self.assertEqual(res.returncode, 1)
        self.assertIn("fetch job1", res.stderr)
        self.server.status = "completed"
        res = self.run_cli("fetch", "job1", "--out", self.out)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(len(self.generated()), 1)

    def test_too_many_jobs_is_explained(self):
        self.server.code = 429
        res = self.run_cli("draft", "x", "--seconds", "5", "--out", self.out, "--max-usd", "1")
        self.assertIn("同時に作れる本数", res.stderr)

    def test_check_tells_bad_token_from_missing_job(self):
        for code, ok in ((404, 0), (401, 1)):
            self.server.code = code
            self.assertEqual(self.run_cli("check").returncode, ok)
        self.assertEqual(self.generated(), [])

    def test_unexpected_hosts_are_refused(self):
        self.server.url = "https://evilkrea.ai/v.mp4"
        res = self.run_cli("fetch", "job1", "--out", self.out)
        self.assertIn("想定外の置き場所", res.stderr)
        res = self.run_cli("fetch", "job1", "--out", self.out, KREA_BASE="https://example.com")
        self.assertIn("127.0.0.1", res.stderr)


if __name__ == "__main__":
    unittest.main()
