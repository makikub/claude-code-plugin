"""Fixture tests for Claude model notes and model cache handoff."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PLUGIN_ROOT = Path(__file__).resolve().parents[1]
HOOK_SCRIPT = PLUGIN_ROOT / "scripts" / "model-notes.sh"
REPOSITORY_ROOT = PLUGIN_ROOT.parent


class ModelNotesHookTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.config_dir = Path(self.temporary.name)
        self.docs_dir = self.config_dir / "docs"
        self.docs_dir.mkdir()
        self.write_notes()

        # Keep the real HOME/CODEX_HOME untouched; Claude's supported config
        # override provides an isolated notes/cache fixture.
        self.environment = os.environ.copy()
        self.environment["CLAUDE_CONFIG_DIR"] = str(self.config_dir)
        self.environment["CLAUDE_PLUGIN_ROOT"] = str(self.config_dir)

    def write_notes(self, sections: str | None = None) -> None:
        notes = sections or """# モデル別の注意点

## claude-fable-5
- Fable 5 note

## claude-fable-5-1
- Fable 5.1 note

## claude-opus-5
- Opus 5 note

## claude-opus-5-5
- Opus 5.5 note
"""
        (self.docs_dir / "model-notes.md").write_text(notes, encoding="utf-8")

    def hook_payload(self, **fields: object) -> dict[str, object]:
        payload: dict[str, object] = {
            "session_id": "session-test",
            "transcript_path": str(self.config_dir / "transcript.jsonl"),
        }
        payload.update(fields)
        return payload

    def run_hook(self, payload: dict[str, object] | str) -> subprocess.CompletedProcess[str]:
        input_text = payload if isinstance(payload, str) else json.dumps(payload)
        result = subprocess.run(
            [str(HOOK_SCRIPT)],
            cwd=REPOSITORY_ROOT,
            input=input_text,
            text=True,
            capture_output=True,
            env=self.environment,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result

    def record_model(self, model: str, session_id: str = "session-test") -> None:
        # dotfiles の statusline.py が書くのと同じ形で session-model キャッシュを置く
        cache = self.config_dir / "session-model" / session_id
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(model, encoding="utf-8")

    def run_prompt(self, session_id: str = "session-test") -> str:
        return self.run_hook(self.hook_payload(session_id=session_id)).stdout

    def cache_path(self, session_id: str = "session-test") -> Path:
        return self.config_dir / "session-model" / session_id

    def marker_path(self, session_id: str = "session-test") -> Path:
        return self.config_dir / "session-model" / f"{session_id}.injected"

    def test_model_boundaries_and_only_known_suffixes_are_normalized(self) -> None:
        self.record_model("claude-fable-5[1m]", "suffix-1m")
        output = self.run_prompt("suffix-1m")
        self.assertIn("Fable 5 note", output)

        self.record_model("claude-fable-5-20260905[1m]", "suffix-date")
        output = self.run_prompt("suffix-date")
        self.assertIn("Fable 5 note", output)

        self.record_model("claude-fable-5[context]", "suffix-context")
        self.assertEqual(self.run_prompt("suffix-context"), "")

        self.record_model("claude-fable-5-1", "version-51")
        output = self.run_prompt("version-51")
        self.assertIn("Fable 5.1 note", output)
        self.assertNotIn("Fable 5 note", output)

        self.record_model("claude-fable-5-1-20260905", "version-51-date")
        output = self.run_prompt("version-51-date")
        self.assertIn("Fable 5.1 note", output)

        self.record_model("claude-opus-5-5[1m]", "opus-55-1m")
        output = self.run_prompt("opus-55-1m")
        self.assertIn("Opus 5.5 note", output)
        self.assertNotIn("Opus 5 note", output)

        self.record_model("claude-opus-5", "opus-5")
        output = self.run_prompt("opus-5")
        self.assertIn("Opus 5 note", output)
        self.assertNotIn("Opus 5.5 note", output)

        for model, session_id in (
            ("claude-fable-5-2", "version-52"),
            ("claude-fable-50", "version-50"),
        ):
            self.record_model(model, session_id)
            self.assertEqual(self.run_prompt(session_id), "")

    def test_same_model_is_suppressed_and_a_b_a_reinjects_each_model(self) -> None:
        self.record_model("claude-fable-5")
        first = self.run_prompt()
        self.assertIn("Fable 5 note", first)
        self.assertEqual(self.run_prompt(), "")

        self.record_model("claude-fable-5-1")
        second = self.run_prompt()
        self.assertIn("Fable 5.1 note", second)

        self.record_model("claude-fable-5")
        third = self.run_prompt()
        self.assertIn("Fable 5 note", third)
        self.assertEqual(self.marker_path().read_text(encoding="utf-8").strip(), "claude-fable-5")

    def test_session_start_is_headless_resets_marker_and_compact_reinjects(self) -> None:
        startup = self.run_hook(
            self.hook_payload(
                hook_event_name="SessionStart",
                source="startup",
                model="claude-fable-5",
            )
        )
        self.assertIn("Fable 5 note", startup.stdout)
        self.assertEqual(self.cache_path().read_text(encoding="utf-8"), "claude-fable-5\n")
        self.assertEqual(
            (self.config_dir / "session-model" / "session-test.active").read_text(encoding="utf-8"),
            "claude-fable-5\n",
        )
        self.assertEqual(self.run_prompt(), "")

        compact = self.run_hook(
            self.hook_payload(
                hook_event_name="SessionStart",
                source="compact",
                model="claude-fable-5",
            )
        )
        self.assertIn("Fable 5 note", compact.stdout)
        self.assertEqual(self.run_prompt(), "")

    def test_session_start_missing_model_does_not_reuse_startup_or_clear_cache(self) -> None:
        self.record_model("claude-fable-5")
        self.run_prompt()

        for source in ("startup", "clear", "resume"):
            result = self.run_hook(self.hook_payload(hook_event_name="SessionStart", source=source))
            self.assertEqual(result.stdout, "")
            self.assertFalse((self.config_dir / "session-model" / "session-test.active").exists())
            self.assertEqual(self.cache_path().read_text(encoding="utf-8"), "")

            # A later statusline update can recover the model after the
            # lifecycle payload omitted it.
            self.record_model("claude-fable-5")
            recovered = self.run_prompt()
            self.assertIn("Fable 5 note", recovered)

    def test_post_model_switch_prefers_to_model_and_unknown_blocks_old_notes(self) -> None:
        initial = self.run_hook(
            self.hook_payload(
                hook_event_name="SessionStart",
                source="startup",
                model="claude-fable-5",
            )
        )
        self.assertIn("Fable 5 note", initial.stdout)

        switched = self.run_hook(
            self.hook_payload(
                hook_event_name="PostModelSwitch",
                source="command",
                from_model="claude-fable-5",
                to_model="claude-fable-5-1",
            )
        )
        self.assertIn("Fable 5.1 note", switched.stdout)
        self.assertEqual(self.cache_path().read_text(encoding="utf-8"), "claude-fable-5-1\n")
        self.assertEqual(self.run_prompt(), "")

        # A statusline invocation that started before the switch can finish
        # later with the old model. The official active state must win.
        self.record_model("claude-fable-5")
        self.assertEqual(self.cache_path().read_text(encoding="utf-8"), "claude-fable-5")
        self.assertEqual(self.run_prompt(), "")

        unknown = self.run_hook(
            self.hook_payload(
                hook_event_name="PostModelSwitch",
                source="picker",
                from_model="claude-fable-5-1",
                to_model="claude-future-9",
            )
        )
        self.assertEqual(unknown.stdout, "")
        self.assertEqual(self.cache_path().read_text(encoding="utf-8"), "claude-future-9\n")
        self.assertEqual(self.run_prompt(), "")

        returned = self.run_hook(
            self.hook_payload(
                hook_event_name="PostModelSwitch",
                source="command",
                from_model="claude-future-9",
                to_model="claude-fable-5",
            )
        )
        self.assertIn("Fable 5 note", returned.stdout)

    def test_post_model_switch_missing_to_model_does_not_infer_from_old_sources(self) -> None:
        self.record_model("claude-fable-5")
        self.run_prompt()

        result = self.run_hook(
            self.hook_payload(
                hook_event_name="PostModelSwitch",
                source="command",
                from_model="claude-fable-5",
            )
        )
        self.assertEqual(result.stdout, "")
        self.assertEqual(self.cache_path().read_text(encoding="utf-8"), "")
        self.assertEqual(self.run_prompt(), "")

    def test_transcript_fallback_ignores_sidechain_broken_and_blank_assistant_rows(self) -> None:
        transcript = self.config_dir / "transcript.jsonl"
        transcript.write_text(
            "\n".join(
                (
                    json.dumps(
                        {
                            "type": "assistant",
                            "isSidechain": True,
                            "message": {"model": "claude-opus-5"},
                        }
                    ),
                    "not json",
                    json.dumps(
                        {
                            "type": "assistant",
                            "isSidechain": False,
                            "message": {"model": "claude-fable-5"},
                        }
                    ),
                    json.dumps(
                        {
                            "type": "assistant",
                            "isSidechain": False,
                            "message": {"model": "   "},
                        }
                    ),
                )
            )
            + "\n",
            encoding="utf-8",
        )
        result = self.run_hook(self.hook_payload())
        self.assertIn("Fable 5 note", result.stdout)
        self.assertNotIn("Opus 5 note", result.stdout)

    def test_malformed_and_missing_payloads_are_non_blocking_and_silent(self) -> None:
        for payload in (
            "not json\n",
            "",
            {},
            {"session_id": "session-test"},
            {"session_id": "session-test", "model": {"id": ""}},
        ):
            with self.subTest(payload=payload):
                result = self.run_hook(payload)
                self.assertEqual(result.stdout, "")
                self.assertEqual(result.stderr, "")



if __name__ == "__main__":
    unittest.main()
