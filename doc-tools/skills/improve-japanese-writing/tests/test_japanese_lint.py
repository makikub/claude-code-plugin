from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_ROOT = Path(__file__).resolve().parents[1]
HOOK_SCRIPT = SKILL_ROOT / "scripts" / "hook.py"
if str(SKILL_ROOT) not in sys.path:
    sys.path.insert(0, str(SKILL_ROOT))

from scripts.add_rule import add_rule  # noqa: E402
from scripts.hook import process  # noqa: E402
from scripts.japanese_lint import (  # noqa: E402
    lint_file,
    lint_text,
    load_rules,
    mask_markdown_code,
)


class JapaneseLintTests(unittest.TestCase):
    def test_initial_rules_detect_the_three_requested_patterns(self) -> None:
        vague = lint_text("この方法は効きます。")
        self.assertEqual([finding.rule_id for finding in vague], ["vague-kiku"])

        contrast = lint_text("速度ではなく安定性を優先します。")
        self.assertEqual([finding.rule_id for finding in contrast], ["unnecessary-negated-contrast"])
        self.assertIn("意味上必要な対比なら維持", contrast[0].guidance)

        endings = lint_text("一つ目です。\n二つ目です。\n三つ目です。\n")
        self.assertEqual([finding.rule_id for finding in endings], ["repeated-polite-ending"])
        self.assertEqual(endings[0].line, 1)

        seihon = lint_text("このファイルを正本とする。")
        self.assertEqual([finding.rule_id for finding in seihon], ["stiff-seihon"])
        self.assertIn("文全体を書き直し", seihon[0].guidance)
        self.assertEqual(lint_text("画面だけでなく出力でも照合する。"), [])

    def test_long_sentence_rule_flags_only_sentences_over_the_threshold(self) -> None:
        over = "あ" * 100 + "。"  # 101字
        findings = lint_text(over)
        self.assertIn("long-sentence", [finding.rule_id for finding in findings])

        under = "あ" * 99 + "。"  # 100字ちょうどは許容
        self.assertNotIn("long-sentence", [finding.rule_id for finding in lint_text(under)])

        fenced = "```\n" + "あ" * 200 + "。\n```\n"
        self.assertEqual(lint_text(fenced), [])

        inline_code = "この定数は `" + "x" * 120 + "` を返す。"
        self.assertEqual(lint_text(inline_code), [])

    def test_list_nest_depth_rule_flags_third_level_items(self) -> None:
        deep = "- 一階層目\n  - 二階層目\n    - 三階層目\n"
        findings = lint_text(deep)
        self.assertEqual([finding.rule_id for finding in findings], ["deep-list-nesting"])
        self.assertEqual(findings[0].line, 3)

        shallow = "- 一階層目\n  - 二階層目\n"
        self.assertEqual(lint_text(shallow), [])

    def test_paragraph_sentence_count_rule_counts_only_prose_blocks(self) -> None:
        endings = ["だ。", "である。", "だろう。", "と思う。", "とみる。", "に尽きる。"]
        dense = "\n".join(f"{index}番目の文{ending}" for index, ending in enumerate(endings, start=1)) + "\n"
        findings = lint_text(dense)
        self.assertEqual([finding.rule_id for finding in findings], ["dense-paragraph"])
        self.assertEqual(findings[0].line, 1)

        split = dense.replace("4番目", "\n4番目", 1)  # 空行で3文ずつに分割
        self.assertEqual(lint_text(split), [])

        bullets = "\n".join(f"- {index}番目の文{ending}" for index, ending in enumerate(endings, start=1)) + "\n"
        self.assertEqual(lint_text(bullets), [])

        # 先頭 `|` を省略したテーブル記法も段落として数えない
        table = "見出しA | 見出しB\n--- | ---\n" + "\n".join(
            f"{index}番目の文{ending} | 補足" for index, ending in enumerate(endings, start=1)
        ) + "\n"
        self.assertEqual(lint_text(table), [])

    def test_fenced_and_inline_code_are_excluded_without_losing_lines(self) -> None:
        document = (
            "説明です。\n"
            "```python\n"
            "print('これは効きます。AではなくBです。')\n"
            "```\n"
            "`これは効きます。` はコードです。\n"
            "実際の説明は効きます。\n"
        )
        masked = mask_markdown_code(document)
        self.assertEqual(masked.count("\n"), document.count("\n"))
        findings = lint_text(document)
        self.assertEqual([finding.rule_id for finding in findings], ["vague-kiku"])
        self.assertEqual(findings[0].line, 6)

    def test_unsupported_extension_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "note.json"
            path.write_text('{"text":"効きます"}', encoding="utf-8")
            self.assertEqual(lint_file(path), [])

    def test_post_tool_use_payloads_for_all_clients(self) -> None:
        for client in ("claude", "cursor", "codex"):
            with self.subTest(client=client), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                document = root / "note.md"
                document.write_text("この方法は効きます。\n", encoding="utf-8")
                if client == "codex":
                    tool_input = {"command": "*** Begin Patch\n*** Update File: note.md\n*** End Patch"}
                else:
                    tool_input = {"file_path" if client == "claude" else "path": "note.md"}
                payload = {
                    "cwd": str(root),
                    "session_id": f"session-{client}",
                    "tool_input": tool_input,
                }
                response = process(payload, client=client, event="post-tool-use", state_dir=root / "state")
                self.assertIsNotNone(response)
                if client == "cursor":
                    self.assertIn("additional_context", response)
                else:
                    self.assertEqual(response["hookSpecificOutput"]["hookEventName"], "PostToolUse")
                    self.assertIn("該当する文全体を書き直してください", response["hookSpecificOutput"]["additionalContext"])

    def test_stop_reinspects_session_paths_and_allows_one_continuation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            document = root / "note.md"
            state = root / "state"
            document.write_text("この方法は効きます。\n", encoding="utf-8")
            base = {"cwd": str(root), "session_id": "stop-session", "tool_input": {"file_path": "note.md"}}
            process(base, client="claude", event="post-tool-use", state_dir=state)

            document.write_text("対象と効果を具体的に説明します。\n", encoding="utf-8")
            self.assertIsNone(
                process({"cwd": str(root), "session_id": "stop-session"}, client="claude", event="stop", state_dir=state)
            )

            document.write_text("この方法は効きます。\n", encoding="utf-8")
            process(base, client="claude", event="post-tool-use", state_dir=state)
            first_stop = process(
                {"cwd": str(root), "session_id": "stop-session"},
                client="claude",
                event="stop",
                state_dir=state,
            )
            self.assertEqual(first_stop["decision"], "block")
            second_stop = process(
                {"cwd": str(root), "session_id": "stop-session"},
                client="claude",
                event="stop",
                state_dir=state,
            )
            self.assertIsNone(second_stop)

    def test_cursor_loop_count_and_claude_compatibility_are_safe(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            document = root / "note.md"
            document.write_text("この方法は効きます。\n", encoding="utf-8")
            state = root / "state"
            cursor_post = process(
                {"cwd": str(root), "session_id": "cursor-session", "tool_input": {"path": "note.md"}},
                client="cursor",
                event="post-tool-use",
                state_dir=state,
            )
            self.assertIn("additional_context", cursor_post)
            for status in ("aborted", "error"):
                self.assertIsNone(
                    process(
                        {"cwd": str(root), "session_id": "cursor-session", "status": status, "loop_count": 0},
                        client="cursor",
                        event="stop",
                        state_dir=state,
                    )
                )
            first = process(
                {"cwd": str(root), "session_id": "cursor-session", "status": "completed", "loop_count": 0},
                client="cursor",
                event="stop",
                state_dir=state,
            )
            self.assertIn("followup_message", first)
            self.assertIsNone(
                process(
                    {"cwd": str(root), "session_id": "cursor-session", "status": "completed", "loop_count": 1},
                    client="cursor",
                    event="stop",
                    state_dir=state,
                )
            )

            duplicate = process(
                {
                    "cwd": str(root),
                    "session_id": "duplicate",
                    "conversation_id": "cursor-conversation",
                    "cursor_version": "1.0",
                    "tool_input": {"file_path": "note.md"},
                },
                client="claude",
                event="post-tool-use",
                state_dir=state,
            )
            self.assertEqual(duplicate, {})

    def test_cursor_workspace_roots_without_cwd(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            workspace = Path(temporary) / "project"
            hook_home = Path(temporary) / "cursor-home"
            outside = Path(temporary) / "outside"
            workspace.mkdir()
            hook_home.mkdir()
            outside.mkdir()
            document = workspace / "note.md"
            other = outside / "other.md"
            document.write_text("この方法は効きます。\n", encoding="utf-8")
            other.write_text("この方法は効きます。\n", encoding="utf-8")
            payload = {
                "conversation_id": "conv",
                "session_id": "cursor-workspace-roots",
                "cursor_version": "3.16.17",
                "tool_name": "Write",
                "tool_input": {"file_path": str(document)},
                "workspace_roots": [str(workspace)],
            }
            previous = os.getcwd()
            try:
                os.chdir(hook_home)
                response = process(
                    payload,
                    client="cursor",
                    event="post-tool-use",
                    state_dir=hook_home / "state",
                )
                ignored = process(
                    {
                        **payload,
                        "session_id": "cursor-outside-root",
                        "tool_input": {"file_path": str(other)},
                    },
                    client="cursor",
                    event="post-tool-use",
                    state_dir=hook_home / "state",
                )
            finally:
                os.chdir(previous)
            self.assertIsNotNone(response)
            self.assertIn("additional_context", response)
            self.assertIn("vague-kiku", response["additional_context"])
            self.assertIsNone(ignored)

    def test_codex_stop_cli_always_emits_json_on_noop_and_fail_open(self) -> None:
        cases = (
            ("{}", None),
            ("not-json", None),
            ("{}", Path(tempfile.gettempdir()) / "missing-japanese-writing-rules.json"),
        )
        for stdin_text, rules_path in cases:
            with self.subTest(stdin_text=stdin_text, rules_path=rules_path), tempfile.TemporaryDirectory() as temporary:
                command = [
                    sys.executable,
                    str(HOOK_SCRIPT),
                    "--client",
                    "codex",
                    "--event",
                    "stop",
                    "--state-dir",
                    str(Path(temporary) / "state"),
                ]
                if rules_path is not None:
                    command.extend(("--rules", str(rules_path)))
                completed = subprocess.run(command, input=stdin_text, text=True, capture_output=True, check=False)
                self.assertEqual(completed.returncode, 0)
                self.assertEqual(completed.stdout, "{}\n")
                self.assertEqual(completed.stderr, "")

    def test_add_rule_rejects_duplicates_and_invalid_regex(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "rules.json"
            shutil.copy(SKILL_ROOT / "references" / "rules.json", path)
            before = path.read_text(encoding="utf-8")
            add_rule(
                path,
                rule_id="specific-example",
                pattern="例示語",
                message="例示語を確認してください。",
                guidance="文全体を読み直してください。",
            )
            self.assertEqual(len(load_rules(path)["rules"]), 8)
            self.assertEqual(len(lint_text("例示語です。", load_rules(path))), 1)
            with self.assertRaisesRegex(ValueError, "duplicate"):
                add_rule(
                    path,
                    rule_id="specific-example",
                    pattern="別の語",
                    message="重複です。",
                    guidance="修正してください。",
                )
            with self.assertRaisesRegex(ValueError, "invalid regex"):
                add_rule(
                    path,
                    rule_id="broken-rule",
                    pattern="[",
                    message="不正です。",
                    guidance="修正してください。",
                )
            self.assertNotEqual(path.read_text(encoding="utf-8"), before)
            self.assertEqual(len(load_rules(path)["rules"]), 8)


if __name__ == "__main__":
    unittest.main()
