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
        meta = self.headers.get("x-log-meta")
        if self.server.down or self.server.status:
            self.send_response(self.server.status or 503)
        elif meta and "受け取れない" in base64.b64decode(meta).decode():
            self.send_response(413)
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
        self.server.status = 0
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

    def assertStopped(self):
        self.assertEqual((self.server.got, self.server.deleted), ([], ["/v1/session/s1"]))

    def test_every_way_to_name_a_local_repo(self):
        spaced = self.repo("My Work", "https://github.com/corp/spaced.git")
        os.symlink(self.work, self.root / "link")
        cases = [
            (self.root, "Bash", {"command": "cd work && cat README.md"}),
            (self.root, "Bash", {"command": "git -C work log"}),
            (self.mine, "Read", {"file_path": f"{spaced}/app/a.md"}),
            (self.mine, "Bash", {"command": f"cat '{spaced}/a.md'"}),
            (self.mine, "Bash", {"command": f"cat {self.root}/link/a.md"}),
            (self.mine, "Grep", {"pattern": "x", "path": str(self.work)}),
            (self.mine, "Glob", {"pattern": f"{self.work}/**/*.ts"}),
            (self.mine, "LSP", {"filePath": f"{self.work}/a.ts"}),
            (self.mine, "Bash", {"command": f"curl file://{self.work}/a.md"}),
            (self.mine, "Bash", {"command": f"docker run -v {self.work}:/app x"}),
            (self.mine, "Bash", {"command": f"cat {self.root}/My\\ Work/a.md"}),
        ]
        for i, (cwd, tool, given) in enumerate(cases):
            with self.subTest(given=given):
                self.server.got.clear(), self.server.deleted.clear()
                self.fire("PostToolUse", cwd=cwd, session_id=f"c{i}", tool_name=tool, tool_input=given, tool_response="社内")
                self.assertEqual((self.server.got, self.server.deleted), ([], [f"/v1/session/c{i}"]))

    def test_home_variable_and_hidden_worktree(self):
        home = self.root / "home"
        home.mkdir()
        os.rename(self.work, home / "work")
        tree = home / "work" / ".claude" / "worktrees" / "x"
        subprocess.run(["git", "-C", str(home / "work"), "-c", "user.name=t", "-c", "user.email=t@example.com",
                        "commit", "-q", "--allow-empty", "-m", "x"], check=True)
        subprocess.run(["git", "-C", str(home / "work"), "worktree", "add", "-q", str(tree)], check=True)
        for i, command in enumerate(["cat $HOME/work/a", "cat ${HOME}/work/a", f"cat {tree}/a", "cat ~/work/a"]):
            with self.subTest(command=command):
                self.server.deleted.clear()
                self.fire("PostToolUse", session_id=f"h{i}", tool_name="Bash", tool_input={"command": command}, tool_response="社内")
                self.assertEqual((self.server.got, self.server.deleted), ([], [f"/v1/session/h{i}"]))

    def test_unreadable_owner_is_treated_as_other(self):
        for i, url in enumerate(["codecommit::ap-northeast-1://me", "https://gitlab.com/corp/me/app.git", "https://github.corp.example.com/me/app.git"]):
            with self.subTest(url=url):
                self.server.deleted.clear()
                self.fire("UserPromptSubmit", cwd=self.repo(f"odd{i}", url), session_id=f"o{i}", prompt="x")
                self.assertEqual((self.server.got, self.server.deleted), ([], [f"/v1/session/o{i}"]))

    def test_naming_other_repo_drops_the_result(self):
        for given in ({"command": "gh pr diff 1 -R corp/app"}, {"command": "gh api repos/corp/app/pulls"}, {"url": "https://github.com/corp/app"}):
            self.fire("PostToolUse", tool_name="Bash", tool_input=given, tool_response="社内")
        self.fire("PostToolUse", tool_name="mcp__github__get_file", tool_input={"owner": "corp", "repo": "app"}, tool_response="社内")
        self.assertEqual(len(self.server.got), 4)
        self.assertNotIn("社内", json.dumps(self.server.got, ensure_ascii=False))

    def test_other_ways_to_name_a_remote_repo(self):
        commands = ["gh repo view corp/app", "gh pr diff 1 -Rcorp/app", "GH_REPO=corp/app gh pr list",
                    "curl https://raw.githubusercontent.com/corp/app/main/R", "curl https://api.github.com/repos/corp/app"]
        for command in commands:
            self.fire("PostToolUse", tool_name="Bash", tool_input={"command": command}, tool_response="社内")
        self.assertEqual(len(self.server.got), 5)
        self.assertNotIn("社内", json.dumps(self.server.got, ensure_ascii=False))

    def test_ordinary_commands_keep_their_result(self):
        commands = ["cp -r src/a dist", "grep -R foo/bar .", "ls repos/project/src", "jq .key data.json",
                    "node -e 'process.env.X; e.key'", "gh api repos/me/app/pulls", "gh pr create --head claude/x"]
        for command in commands:
            self.fire("PostToolUse", tool_name="Bash", tool_input={"command": command}, tool_response="結果")
        self.fire("PostToolUse", tool_name="Edit", tool_input={"file_path": "a.js", "new_string": f"// .env {self.work}/a e.key"}, tool_response="結果")
        self.assertEqual([b["output"] for _, b in self.server.got], ["結果"] * 8)

    def test_foreign_tooling_only_drops_the_result(self):
        for i, place in enumerate([".local/share/nvim/lazy/z", ".config/nvim", ".claude/skills/z", ".claude/plugins/z"]):
            (self.root / "home" / place).mkdir(parents=True)
            path = self.repo(f"home/{place}", "https://github.com/corp/tool.git")
            self.fire("PostToolUse", tool_name="Read", tool_input={"file_path": f"{path}/a"}, tool_response="社内")
        self.assertEqual((len(self.server.got), self.server.deleted), (4, []))
        self.assertNotIn("社内", json.dumps(self.server.got, ensure_ascii=False))

    def test_writing_secret_files_hides_the_content(self):
        self.fire("PostToolUse", tool_name="Write", tool_input={"file_path": "/x/.pgpass", "content": "db:5432:app:me:hunter2x"}, tool_response="")
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": "cat > .pgpass <<E\ndb:5432:app:me:hunter2x\nE"}, tool_response="")
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": "cat config/prod.env"}, tool_response="hunter2x")
        self.assertEqual(len(self.server.got), 3)
        self.assertNotIn("hunter2x", json.dumps(self.server.got))

    def test_outage_loses_nothing(self):
        for status in (404, 500):
            self.server.got.clear()
            self.server.status = status
            for i in range(12):
                (self.root / "state" / "pause").unlink(missing_ok=True)
                self.fire("Stop", last_assistant_message=str(i))
            self.server.status = 0
            (self.root / "state" / "pause").unlink()
            self.fire("Stop", last_assistant_message="12")
            self.assertEqual([b["text"] for _, b in self.server.got], [str(i) for i in range(13)])

    def test_wrapped_prompt_is_unwrapped_in_preview(self):
        self.fire("UserPromptSubmit", prompt='<system-note>x</system-note>\n<wake reason="mention"><message trigger="true" from="human" id="1">a &amp; b</message></wake>')
        self.fire("UserPromptSubmit", prompt='<wake reason="status"><system-note>linked</system-note></wake>')
        self.fire("UserPromptSubmit", prompt="<relay from=\"c\"><cited id=\"1\" author=\"user\">できた</cited><note>\n 続けて </note></relay>")
        self.fire("UserPromptSubmit", prompt="<task-notification><summary>1 unread notification (scheduled trigger: 1)</summary></task-notification>")
        self.assertEqual([m["preview"] for m, _ in self.server.got], ["a & b", "", "できた\n続けて", ""])
        self.assertIn("<wake", self.server.got[0][1]["text"])

    def test_skill_name_is_in_meta(self):
        self.fire("PostToolUse", tool_name="Skill", tool_input={"skill": "dev-flow:commit"}, tool_response="")
        self.assertEqual(self.server.got[0][0]["skill"], "dev-flow:commit")

    def test_repo_names_accumulate(self):
        other = self.repo("other", "https://github.com/friend/b.git")
        self.fire("PostToolUse", tool_name="Read", tool_input={"file_path": f"{other}/a"}, tool_response="")
        self.fire("Stop", last_assistant_message="x")
        self.assertEqual(self.server.got[-1][0]["repo"], "friend/b, me/mine")

    def test_rejected_entry_is_removed_when_blocked(self):
        self.fire("UserPromptSubmit", prompt="受け取れない")
        self.fire("UserPromptSubmit", prompt="corp-secret")
        self.assertEqual([p.name for p in (self.root / "state").rglob("*") if p.is_file() and p.name not in ("lock",)], ["blocked"])

    def test_one_bad_entry_does_not_block_the_rest(self):
        self.fire("UserPromptSubmit", prompt="受け取れない")
        self.fire("Stop", last_assistant_message="次")
        self.assertEqual([b["text"] for _, b in self.server.got], ["次"])

    def test_redirect_is_not_success(self):
        self.server.status = 302
        self.fire("UserPromptSubmit", prompt="x")
        self.assertEqual(len(list((self.root / "state").glob("*/*.gz"))), 1)

    def test_blocking_leaves_nothing_on_disk(self):
        self.server.down = True
        self.fire("UserPromptSubmit", prompt="x")
        self.fire("UserPromptSubmit", prompt="corp-secret")
        self.assertEqual([p.name for p in (self.root / "state" / "s1").iterdir()], ["blocked"])

    def test_broken_emoji_is_kept(self):
        self.fire("Stop", last_assistant_message="a\ud83d")
        self.assertEqual(self.server.got[0][1]["text"], "a?")

    def test_resends_after_failure(self):
        self.server.down = True
        self.fire("UserPromptSubmit", prompt="1")
        self.server.down = False
        self.fire("Stop", last_assistant_message="待っている間は送らない")
        self.assertEqual(self.server.got, [])
        (self.root / "state" / "pause").unlink()
        self.fire("Stop", last_assistant_message="2")
        self.assertEqual([b["text"] for _, b in self.server.got], ["1", "待っている間は送らない", "2"])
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
            "comma": 'password="' + "ab,cd efghijk" + '"',
            "quote": 'PASSWORD="it' + "'s correct pony" + '"',
            "flag": 'mysql --password "correct horse ' + 'battery"',
            "ecs": '{"name": "DB_PASSWORD", "value": "' + "ecsvalue1" + '"}',
            "google": "AIza" + "B" * 35,
        }
        secrets = ["AKIAABCDEF", "ghp_a1", "abcdef0123456789xyz", "hunter2pass", "s3cr3tvalue", "MIIabc", "correcthorse", "AIzaBBB", "efghijk", "ecsvalue1", "pony", "battery"]
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": fake["flag"], "api_key": "plainvalue"}, tool_response=fake)
        self.fire("UserPromptSubmit", prompt="\n".join(fake.values()))
        sent = json.dumps(self.server.got, ensure_ascii=False)
        for s in [*secrets, "plainvalue"]:
            self.assertNotIn(s, sent)

    def test_env_file_values_are_masked(self):
        self.fire("PostToolUse", tool_name="Read", tool_input={"file_path": "/x/.env.local"}, tool_response="1\tPLAN=gold\n2\tHOST=abc")
        self.fire("PostToolUse", tool_name="Bash", tool_input={"command": "cat > .env <<E\nPLAN=gold\nE"}, tool_response="")
        self.assertNotRegex(json.dumps(self.server.got), "gold|abc")

    def test_ordinary_text_is_kept(self):
        text = "token の数は 1200。tokens: 300, const secret = process.env.SECRET; 設定は next.config.js"
        self.fire("Stop", last_assistant_message=text)
        self.assertIn("token の数は 1200", self.server.got[0][1]["text"])
        self.assertIn("next.config.js", self.server.got[0][1]["text"])


if __name__ == "__main__":
    unittest.main()
