import base64
import gzip
import json
import os
import subprocess
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "send-log"


class Server(BaseHTTPRequestHandler):
    def _handle(self):
        data = self.rfile.read(int(self.headers.get("content-length") or 0))
        if self.server.down:
            self.send_response(503)
        else:
            if self.command == "POST":
                meta = json.loads(base64.b64decode(self.headers["x-log-meta"]))
                self.server.got.append((meta, json.loads(gzip.decompress(data))))
            else:
                self.server.deleted.append(self.path)
            self.send_response(200)
        self.send_header("content-length", "0")
        self.end_headers()

    do_POST = do_DELETE = _handle

    def log_message(self, *_):
        pass


class SendLog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.server = HTTPServer(("127.0.0.1", 0), Server)
        self.server.got, self.server.deleted, self.server.down = [], [], False
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.mine = self.repo("mine", "git@github-alias:me/mine.git")
        self.work = self.repo("work", "https://github.com/corp/app.git")
        self.plain = self.root / "plain"
        self.plain.mkdir()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.tmp.cleanup()

    def repo(self, name, remote):
        path = self.root / name
        subprocess.run(["git", "init", "-q", str(path)], check=True)
        subprocess.run(["git", "-C", str(path), "remote", "add", "origin", remote], check=True)
        return path

    def fire(self, name, cwd=None, env=None, **fields):
        event = {"session_id": "s1", "hook_event_name": name, "cwd": str(cwd or self.mine), **fields}
        base = {k: v for k, v in os.environ.items() if not k.startswith(("HARNESS_", "CLAUDE_CODE_REMOTE"))}
        base.update(
            HOME=str(self.root / "home"), HARNESS_LOG_STATE=str(self.root / "state"), NO_PROXY="127.0.0.1",
            HARNESS_LOG_URL=f"http://127.0.0.1:{self.server.server_port}", HARNESS_LOG_OWNERS="me friend",
            HARNESS_LOG_DENY=r"corp-secret|corp\.example",
        )
        base.update(env or {})
        r = subprocess.run([str(SCRIPT)], input=json.dumps(event), text=True, capture_output=True, env=base)
        self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_sends_prompt_tool_and_reply(self):
        self.fire("UserPromptSubmit", prompt="直して")
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": "ls", "description": "一覧"}, tool_response={"stdout": "x" * 100000})
        self.fire("PostToolUseFailure", tool_name="Bash", tool_input={"command": "false"}, error="Exit code 1")
        self.fire("Stop", last_assistant_message="直しました")
        kinds = [(m["kind"], m.get("ok")) for m, _ in self.server.got]
        self.assertEqual(kinds, [("prompt", None), ("tool", True), ("tool", False), ("reply", None)])
        self.assertEqual(len(self.server.got[1][1]["output"]["stdout"]), 100000)
        self.assertEqual(self.server.got[0][0]["repo"], "me/mine")

    def test_no_config_does_nothing(self):
        self.fire("UserPromptSubmit", prompt="x", env={"HARNESS_LOG_OWNERS": ""})
        self.assertFalse((self.root / "state").exists())

    def test_other_owner_is_never_sent(self):
        self.fire("UserPromptSubmit", cwd=self.work, prompt="x")
        self.assertEqual(self.server.got, [])

    def test_unknown_waits_until_repo_is_seen(self):
        self.fire("UserPromptSubmit", cwd=self.plain, prompt="どこの話か不明")
        self.assertEqual(self.server.got, [])
        self.fire("PostToolUse", cwd=self.plain, tool_name="Read", tool_input={"file_path": str(self.mine / "a")}, tool_response="a")
        self.assertEqual([m["kind"] for m, _ in self.server.got], ["prompt", "tool"])

    def test_touching_other_repo_stops_and_purges(self):
        self.fire("UserPromptSubmit", prompt="x")
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": f"cat {self.work}/README.md"}, tool_response="社内")
        self.fire("Stop", last_assistant_message="y")
        self.assertEqual(len(self.server.got), 1)
        self.assertEqual(self.server.deleted, ["/v1/session/s1"])

    def test_relative_path_to_other_repo(self):
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": "cd ../work && ls"}, tool_response="x")
        self.assertEqual((self.server.got, self.server.deleted), ([], ["/v1/session/s1"]))

    def test_deny_word_in_prompt_stops_session(self):
        self.fire("UserPromptSubmit", prompt="CORP-SECRET の件")
        self.assertEqual((self.server.got, self.server.deleted), ([], ["/v1/session/s1"]))

    def test_deny_word_in_output_drops_only_the_text(self):
        self.fire("PostToolUse", tool_name="Read", tool_input={"file_path": "a"}, tool_response="corp.example のこと")
        self.fire("Stop", last_assistant_message="corp.example でした")
        self.assertNotIn("corp.example", json.dumps(self.server.got, ensure_ascii=False))
        self.assertEqual(len(self.server.got), 2)

    def test_cloud_checks_every_repo_beside_each_other(self):
        env = {"CLAUDE_CODE_REMOTE": "true", "CLAUDE_CODE_REMOTE_SESSION_ID": "cse_1"}
        self.fire("UserPromptSubmit", cwd=self.root, prompt="x", env=env)
        self.assertEqual((self.server.got, self.server.deleted), ([], ["/v1/session/cse_1"]))

    def test_external_service_output_is_not_sent(self):
        self.fire("PostToolUse", tool_name="mcp__Slack__slack_read_channel", tool_input={"channel": "C1"}, tool_response="社内の会話")
        self.assertNotIn("社内の会話", json.dumps(self.server.got, ensure_ascii=False))

    def test_thread_reply_is_recorded_as_reply(self):
        self.fire("PostToolUse", tool_name="mcp__hearthbot__post_message", tool_input={"text": "できました"}, tool_response="ok")
        self.assertEqual((self.server.got[0][0]["kind"], self.server.got[0][1]), ("reply", {"text": "できました"}))

    def test_resends_after_failure(self):
        self.server.down = True
        self.fire("UserPromptSubmit", prompt="1")
        self.server.down = False
        self.fire("Stop", last_assistant_message="2")
        self.assertEqual([b["text"] for _, b in self.server.got], ["1", "2"])
        self.assertEqual(list((self.root / "state").glob("*/*.gz")), [])

    def test_secrets_are_masked(self):
        fake = {
            "aws": "AKIA" + "ABCDEFGHIJKLMNOP",
            "gh": "ghp_" + "a1" * 18,
            "bearer": "Authorization: Bearer " + "abcdef0123456789xyz",
            "url": "postgres://app:" + "hunter2pass" + "@db/x",
            "json": '{"client_secret": "' + "s3cr3tvalue" + '"}',
            "pem": "-----BEGIN PRIVATE KEY-----\nMIIabc\n-----END PRIVATE KEY-----",
            "env": "DB_PASSWORD=" + "correcthorse",
            "flag": "mysql --password " + "correcthorse",
            "google": "AIza" + "B" * 35,
        }
        secrets = ["AKIAABCDEF", "ghp_a1", "abcdef0123456789xyz", "hunter2pass", "s3cr3tvalue", "MIIabc", "correcthorse", "AIzaBBB"]
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": fake["flag"], "api_key": "plainvalue"}, tool_response=fake)
        self.fire("UserPromptSubmit", prompt="\n".join(fake.values()))
        sent = json.dumps(self.server.got, ensure_ascii=False)
        for s in [*secrets, "plainvalue"]:
            self.assertNotIn(s, sent)

    def test_env_file_values_are_masked(self):
        self.fire("PostToolUse", tool_name="Read", tool_input={"file_path": "/x/.env.local"}, tool_response="1\tPLAN=gold\n2\tHOST=abc")
        sent = self.server.got[0][1]["output"]
        self.assertNotRegex(sent, "gold|abc")
        self.assertIn("PLAN=", sent)

    def test_ordinary_text_is_kept(self):
        text = "token の数は 1200。tokens: 300, const secret = process.env.SECRET; 設定は next.config.js"
        self.fire("Stop", last_assistant_message=text)
        self.assertIn("token の数は 1200", self.server.got[0][1]["text"])
        self.assertIn("next.config.js", self.server.got[0][1]["text"])


if __name__ == "__main__":
    unittest.main()
