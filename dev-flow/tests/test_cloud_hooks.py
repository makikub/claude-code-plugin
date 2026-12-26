"""クラウド（CLAUDE_CODE_REMOTE=true）とローカルでのフックの出し分けを確かめる。"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
PR_URL = "https://github.com/o/r/pull/12"
API_CREATE = "gh api repos/o/r/pulls -f title='t' -f head='b' -f base='main' --jq .html_url"


class HookTestCase(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)

    def run_hook(self, script: str, payload: dict, cloud: bool) -> str:
        env = os.environ.copy()
        for key in ("CLAUDE_CODE_REMOTE", "PUSH_REVIEW_RUNNING"):
            env.pop(key, None)
        env["HOME"] = str(self.home)
        env["PATH"] = f"{self.home / 'bin'}:{env['PATH']}"
        if cloud:
            env["CLAUDE_CODE_REMOTE"] = "true"
        done = subprocess.run(
            [str(SCRIPTS / script)], input=json.dumps(payload), env=env,
            capture_output=True, text=True, check=True, timeout=30,
        )
        return done.stdout


class PrFollowupTests(HookTestCase):
    def followup(self, command: str, stdout: str = PR_URL, cloud: bool = True) -> str:
        payload = {"tool_input": {"command": command}, "tool_response": {"stdout": stdout}}
        out = self.run_hook("pr-followup-inject.sh", payload, cloud)
        return json.loads(out)["hookSpecificOutput"]["additionalContext"] if out else ""

    def test_cloud_detects_api_create(self) -> None:
        message = self.followup(API_CREATE)
        self.assertIn(PR_URL, message)
        self.assertIn("references/cloud.md", message)

    def test_cloud_detects_multiline_and_quoted(self) -> None:
        command = "git push -u origin b &&\ngh api -X POST \"repos/o/r/pulls\" \\\n  -f title=t \\\n  -f head=b -f base=main"
        self.assertIn(PR_URL, self.followup(command))

    def test_cloud_reports_only_created_pr(self) -> None:
        stdout = json.dumps({"html_url": PR_URL, "body": "see https://github.com/o/r/pull/3"})
        message = self.followup(API_CREATE, stdout)
        self.assertIn("/pull/12", message)
        self.assertNotIn("/pull/3", message)

    def test_cloud_ignores_reads_and_failures(self) -> None:
        self.assertEqual("", self.followup("gh api repos/o/r/pulls --jq '.[].html_url'"))
        self.assertEqual("", self.followup("gh api repos/o/r/pulls/12"))
        self.assertEqual("", self.followup("gh api repos/o/r/pulls/12/comments -f body=x"))
        self.assertEqual("", self.followup(API_CREATE, "HTTP 422"))

    def test_local_is_unchanged(self) -> None:
        self.assertEqual("", self.followup(API_CREATE, cloud=False))
        message = self.followup("gh pr create --fill", cloud=False)
        self.assertIn("（デスクトップアプリは PR モニタ、CLI は /loop の提案）", message)
        self.assertNotIn("cloud.md", message)


class PushReviewTests(HookTestCase):
    def setUp(self) -> None:
        super().setUp()
        # 裏で起動された claude を記録するだけの偽物
        fake = self.home / "bin" / "claude"
        fake.parent.mkdir()
        fake.write_text('#!/bin/bash\ncat > "$HOME/claude-called"\necho \'{"result":"ok"}\'\n')
        fake.chmod(0o755)
        self.repo = self.home / "repo"
        self.repo.mkdir()
        self.git("init", "-q", "-b", "main")
        (self.repo / ".claude").mkdir()
        (self.repo / ".claude" / "push-review").touch()
        self.git("add", ".")
        self.git("commit", "-qm", "one")
        self.git("commit", "-qm", "two", "--allow-empty")
        self.base, self.head = self.git("rev-parse", "HEAD~1", "HEAD").split()

    def git(self, *args: str) -> str:
        return subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-C", str(self.repo), *args],
            check=True, capture_output=True, text=True,
        ).stdout

    def push(self, cloud: bool) -> str:
        payload = {
            "cwd": str(self.repo),
            "tool_input": {"command": "git push"},
            "tool_response": {"stderr": f"   {self.base[:7]}..{self.head[:7]}  main -> main"},
        }
        return self.run_hook("push-review-dispatch.sh", payload, cloud)

    def claude_called(self, wait: float) -> bool:
        deadline = time.time() + wait
        while time.time() < deadline:
            if (self.home / "claude-called").exists():
                return True
            time.sleep(0.05)
        return False

    def test_cloud_hands_review_to_session(self) -> None:
        message = json.loads(self.push(cloud=True))["hookSpecificOutput"]["additionalContext"]
        self.assertIn(f"{self.base}..{self.head}", message)
        self.assertIn("dev-flow:code-reviewer", message)
        self.assertFalse(self.claude_called(1))
        self.assertEqual("", self.push(cloud=True))

    def test_local_still_spawns_background_review(self) -> None:
        self.assertIn("裏で開始しました", self.push(cloud=False))
        self.assertTrue(self.claude_called(10))
        # 実行が終わるまで待ってから一時ディレクトリを消す
        for _ in range(100):
            if list((self.home / ".claude" / "push-reviews").glob("*/.unread")):
                break
            time.sleep(0.05)


if __name__ == "__main__":
    unittest.main()
