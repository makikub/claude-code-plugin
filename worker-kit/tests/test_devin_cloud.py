"""devin-cloud を偽のローカル API で確かめる（ネットワーク不要、利用枠を使わない）。"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "devin-cloud"
ORG = "/v3/organizations/org-1/sessions"
SESSION = {"session_id": "devin-abc", "url": "https://app.devin.ai/sessions/abc", "status": "running",
           "status_detail": "finished", "acus_consumed": 0.4,
           "pull_requests": [{"pr_url": "https://github.com/o/r/pull/1", "pr_state": "open"}]}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def handle_any(self):
        size = int(self.headers.get("Content-Length") or 0)
        body = json.loads(self.rfile.read(size)) if size else None
        srv = self.server
        srv.seen.append((self.command, self.path, body, self.headers.get("Authorization")))
        code, out = 200, {}
        if srv.fail:
            code, out = srv.fail, {"title": "denied"}
        elif srv.redirect:
            self.send_response(302)
            self.send_header("Location", "http://127.0.0.1:9/steal")
            self.end_headers()
            return
        elif self.path == "/v3/self":
            out = {"principal_type": "service_user", "org_id": "org-1", "service_user_name": "x"}
        elif "/messages?" in self.path:
            if "after=c1" in self.path:
                out = {"items": [{"source": "devin", "message": "done"}], "has_next_page": False}
            else:
                out = {"items": [{"source": "devin", "message": "start"}, {"source": "user", "message": "hi"}],
                       "has_next_page": True, "end_cursor": "c1"}
        elif self.path.startswith(ORG + "?"):
            out = {"items": [SESSION]}
        else:
            out = SESSION
        data = json.dumps(out).encode()
        self.send_response(code)
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_DELETE = handle_any


class DevinCloudTest(unittest.TestCase):
    def setUp(self):
        self.srv = HTTPServer(("127.0.0.1", 0), Fake)
        self.srv.seen, self.srv.fail, self.srv.redirect = [], None, False
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory()
        self.text = Path(self.tmp.name) / "p.md"
        self.text.write_text("do it", encoding="utf-8")

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.tmp.cleanup()

    def run_cli(self, *args, **env):
        base = {k: v for k, v in os.environ.items() if not k.startswith("DEVIN_") and "proxy" not in k.lower()}
        base["DEVIN_CLOUD_BASE"] = f"http://127.0.0.1:{self.srv.server_port}"
        base.update(env)
        return subprocess.run([sys.executable, str(SCRIPT), *args], env=base, capture_output=True, text=True)

    def posts(self):
        return [s for s in self.srv.seen if s[0] == "POST"]

    def test_check_sends_no_key_unless_set(self):
        r = self.run_cli("check")
        self.assertEqual(json.loads(r.stdout), {"principal_type": "service_user", "org_id": "org-1"})
        self.assertIsNone(self.srv.seen[0][3])
        self.run_cli("check", DEVIN_API_KEY="cog_x")
        self.assertEqual(self.srv.seen[1][3], "Bearer cog_x")

    def test_create_needs_go(self):
        r = self.run_cli("create", "--prompt-file", str(self.text), "--max-acu", "2")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(self.srv.seen, [])
        self.assertIn("まだ送っていません", r.stderr)
        self.assertIn("ドルの上限を付けられない", r.stderr)
        self.assertEqual(json.loads(r.stdout)["max_acu_limit"], 2)
        self.assertEqual(self.run_cli("create", "--prompt-file", str(self.text), "--max-acu", "0", "--go").returncode, 1)
        self.assertEqual(self.posts(), [])

    def test_create(self):
        r = self.run_cli("create", "--prompt-file", str(self.text), "--repo", "o/r", "--mode", "lite", "--max-acu", "2", "--go")
        self.assertEqual(json.loads(r.stdout)["session_id"], "devin-abc")
        self.assertEqual(self.posts()[0][1:3], (ORG, {
            "prompt": "do it", "tags": ["claude-code"], "repos": ["o/r"], "devin_mode": "lite", "max_acu_limit": 2}))

    def test_status_reads_all_pages_and_accepts_url(self):
        r = self.run_cli("status", "https://app.devin.ai/sessions/abc")
        out = json.loads(r.stdout)
        self.assertEqual((out["verdict"], out["devin_messages"]), ("完了", ["done"]))
        self.assertIn(ORG + "/devin-abc", [s[1] for s in self.srv.seen])
        out = json.loads(self.run_cli("status", "devin-abc", "--all").stdout)
        self.assertEqual(out["devin_messages"], ["start", "done"])

    def test_usage_is_in_dollars_and_zero_acu_is_not_reported(self):
        out = json.loads(self.run_cli("status", "devin-abc").stdout)
        self.assertIn("API では取れない", out["usage"]["on_demand_usd"])
        self.assertEqual(out["usage"]["acus"], 0.4)
        with mock.patch.dict(SESSION, {"on_demand_usage": 0, "acus_consumed": 0.0}):
            out = json.loads(self.run_cli("status", "devin-abc").stdout)
        self.assertEqual(out["usage"], {"on_demand_usd": 0})

    def test_send_needs_go(self):
        self.run_cli("send", "devin-abc", "--message-file", str(self.text))
        self.assertEqual(self.srv.seen, [])
        self.run_cli("send", "devin-abc", "--message-file", str(self.text), "--go")
        self.assertEqual(self.posts()[0][1:3], (ORG + "/devin-abc/messages", {"message": "do it"}))

    def test_list_and_stop(self):
        self.assertEqual(json.loads(self.run_cli("list").stdout)[0]["verdict"], "完了")
        self.run_cli("stop", "devin-abc")
        self.assertEqual(self.srv.seen[-1][:2], ("DELETE", ORG + "/devin-abc"))

    def test_errors(self):
        self.srv.fail = 401
        r = self.run_cli("check")
        self.assertEqual(r.returncode, 1)
        self.assertIn("Network secrets", r.stderr)
        self.assertEqual(self.run_cli("status", "../../self").returncode, 1)

    def test_never_follows_redirect_or_other_host(self):
        self.srv.redirect = True
        r = self.run_cli("check", DEVIN_API_KEY="cog_x")
        self.assertEqual(r.returncode, 1)
        self.assertIn("HTTP 302", r.stderr)
        r = self.run_cli("check", DEVIN_CLOUD_BASE="https://example.com")
        self.assertIn("127.0.0.1", r.stderr)


if __name__ == "__main__":
    unittest.main()
