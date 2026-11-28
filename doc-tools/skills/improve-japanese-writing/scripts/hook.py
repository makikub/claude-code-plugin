#!/usr/bin/env python3
"""Cross-client hook adapter for the Japanese writing linter.

Each supported client sends a slightly different JSON envelope and expects a
different response shape.  The linter itself remains client-neutral; this
module only extracts edited paths, keeps per-session state in the system temp
directory, and translates correction context into the client contract.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, Mapping, Sequence

try:
    from .japanese_lint import (
        DEFAULT_RULES_PATH,
        Finding,
        format_findings,
        is_supported_path,
        lint_file,
        load_rules,
    )
except ImportError:  # Running this file directly from a hook command.
    from japanese_lint import (  # type: ignore
        DEFAULT_RULES_PATH,
        Finding,
        format_findings,
        is_supported_path,
        lint_file,
        load_rules,
    )


_PATCH_PATH_RE = re.compile(r"^\*\*\*\s+(?:Update|Add|Delete|Move to)\s+File:\s*(.+?)\s*$", re.MULTILINE)


def process(
    payload: Mapping[str, Any],
    *,
    client: str,
    event: str,
    state_dir: str | Path | None = None,
    rules_path: str | Path = DEFAULT_RULES_PATH,
) -> dict[str, Any] | None:
    """Process one hook event and return a client response, if needed.

    Hook failures intentionally return ``None`` (fail-open): a writing lint
    should never prevent an agent from continuing because its own diagnostic
    machinery is unavailable.
    """

    if client not in {"claude", "cursor", "codex"} or event not in {"post-tool-use", "stop"}:
        return None
    try:
        # Cursor can load Claude-compatible settings in addition to its native
        # hooks.  Treat unmistakable Cursor envelopes as already handled when
        # this adapter was invoked as ``--client claude``.
        if client == "claude" and _looks_like_cursor_payload(payload):
            return {}
        roots = _payload_roots(payload)
        cwd = roots[0]
        root = Path(state_dir) if state_dir is not None else _default_state_dir(client)
        session_key = _session_key(payload, cwd)
        state_path = root / f"{session_key}.json"
        state = _read_state(state_path)
        rules = load_rules(rules_path)

        if event == "post-tool-use":
            paths = _extract_target_paths(payload, roots)
            findings_by_path: dict[Path, list[Finding]] = {}
            stored_paths = {Path(path) for path in state.get("paths", []) if isinstance(path, str)}
            for path in paths:
                stored_paths.add(path)
                findings = lint_file(path, rules)
                if findings:
                    findings_by_path[path] = findings
            state["cwd"] = str(cwd)
            state["paths"] = sorted(str(path) for path in stored_paths)
            # A new edit is evidence that the agent is acting on the previous
            # feedback, so the next stop may receive one fresh continuation.
            state["stop_attempts"] = 0
            _write_state(state_path, state)
            return _post_tool_response(client, findings_by_path)

        # Stop checks only paths recorded by post-tool-use for this session.
        paths = [Path(path) for path in state.get("paths", []) if isinstance(path, str)]
        findings_by_path = {}
        for path in paths:
            findings = lint_file(path, rules)
            if findings:
                findings_by_path[path] = findings
        if not findings_by_path:
            state["stop_attempts"] = 0
            _write_state(state_path, state)
            return None
        if _stop_loop_active(payload, client) or int(state.get("stop_attempts", 0)) >= 1:
            return None

        state["stop_attempts"] = 1
        _write_state(state_path, state)
        return _stop_response(client, findings_by_path)
    except Exception:
        # Hook commands must fail open for malformed envelopes, inaccessible
        # files, corrupt temp state, and rule-loading errors alike.
        return None


def _looks_like_cursor_payload(payload: Mapping[str, Any]) -> bool:
    return any(
        marker in payload
        for marker in ("cursor_version", "cursorVersion", "conversation_id", "loop_count")
    )


def _payload_roots(payload: Mapping[str, Any]) -> list[Path]:
    """Resolve allowed project roots from a client envelope.

    Cursor user hooks run from ``~/.cursor`` and send ``workspace_roots``
    without ``cwd``.  Fall back to the process working directory only when
    the payload has no usable root of its own.
    """

    roots: list[Path] = []
    seen: set[Path] = set()

    def add(raw: Any) -> None:
        if raw is None or isinstance(raw, bool):
            return
        if isinstance(raw, (list, tuple)):
            for item in raw:
                add(item)
            return
        path = Path(str(raw)).expanduser()
        if not path.is_absolute():
            path = Path.cwd() / path
        try:
            resolved = path.resolve()
        except OSError:
            return
        if resolved in seen:
            return
        seen.add(resolved)
        roots.append(resolved)

    add(payload.get("cwd"))
    add(payload.get("working_directory"))
    add(payload.get("workspace_roots"))
    add(payload.get("workspaceRoots"))
    if not roots:
        add(os.getcwd())
    return roots


def _payload_cwd(payload: Mapping[str, Any]) -> Path:
    return _payload_roots(payload)[0]


def _is_under_any_root(path: Path, roots: Sequence[Path]) -> bool:
    for root in roots:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            continue
    return False


def _session_key(payload: Mapping[str, Any], cwd: Path) -> str:
    raw = payload.get("session_id") or payload.get("sessionId") or payload.get("conversation_id") or payload.get("id")
    if raw is None:
        raw = f"{cwd}:default"
    digest = hashlib.sha256(str(raw).encode("utf-8")).hexdigest()[:32]
    return digest


def _default_state_dir(client: str) -> Path:
    return Path(tempfile.gettempdir()) / "improve-japanese-writing" / client


def _read_state(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, UnicodeError, json.JSONDecodeError):
        return {}


def _write_state(path: Path, state: Mapping[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(dict(state), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def _extract_target_paths(payload: Mapping[str, Any], roots: Path | Sequence[Path]) -> list[Path]:
    resolved_roots = (roots,) if isinstance(roots, Path) else tuple(roots)
    if not resolved_roots:
        return []
    cwd = resolved_roots[0]
    tool_input = payload.get("tool_input")
    values: list[str] = []

    def collect(value: Any, key: str | None = None) -> None:
        if isinstance(value, str):
            if key in {"file_path", "filePath", "path", "filename", "target"}:
                values.append(value)
            if "*** " in value and "File:" in value:
                values.extend(match.group(1) for match in _PATCH_PATH_RE.finditer(value))
        elif isinstance(value, Mapping):
            for child_key, child_value in value.items():
                collect(child_value, str(child_key))
        elif isinstance(value, (list, tuple)):
            for child in value:
                collect(child, key)

    collect(tool_input)
    collect(payload.get("file_path"), "file_path")
    collect(payload.get("path"), "path")

    paths: list[Path] = []
    seen: set[Path] = set()
    for raw in values:
        candidate = Path(raw).expanduser()
        if not candidate.is_absolute():
            candidate = cwd / candidate
        try:
            resolved = candidate.resolve()
        except OSError:
            continue
        if not _is_under_any_root(resolved, resolved_roots):
            continue
        if not is_supported_path(resolved) or resolved in seen:
            continue
        seen.add(resolved)
        paths.append(resolved)
    return paths


def _stop_loop_active(payload: Mapping[str, Any], client: str) -> bool:
    if client in {"claude", "codex"}:
        return bool(payload.get("stop_hook_active", False))
    status = payload.get("status")
    if status is not None and status != "completed":
        return True
    try:
        return int(payload.get("loop_count", 0)) >= 1
    except (TypeError, ValueError):
        return True


def _combined_message(findings_by_path: Mapping[Path, Sequence[Finding]]) -> str:
    return "\n\n".join(
        format_findings(findings, path=path)
        for path, findings in sorted(findings_by_path.items(), key=lambda item: str(item[0]))
    )


def _post_tool_response(client: str, findings_by_path: Mapping[Path, Sequence[Finding]]) -> dict[str, Any] | None:
    if not findings_by_path:
        return None
    message = _combined_message(findings_by_path)
    if client == "cursor":
        return {"additional_context": message}
    return {
        "hookSpecificOutput": {
            "hookEventName": "PostToolUse",
            "additionalContext": message,
        }
    }


def _stop_response(client: str, findings_by_path: Mapping[Path, Sequence[Finding]]) -> dict[str, Any]:
    message = _combined_message(findings_by_path)
    if client == "cursor":
        return {"followup_message": message}
    return {"decision": "block", "reason": message}


def _main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=("claude", "cursor", "codex"), required=True)
    parser.add_argument("--event", choices=("post-tool-use", "stop"), required=True)
    parser.add_argument("--state-dir", type=Path)
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES_PATH)
    args = parser.parse_args(argv)
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, Mapping):
            response = None
        else:
            response = process(
                payload,
                client=args.client,
                event=args.event,
                state_dir=args.state_dir,
                rules_path=args.rules,
            )
        _print_response(response, client=args.client, event=args.event)
    except Exception:
        # Malformed stdin and all unexpected errors are fail-open.  Codex Stop
        # still requires a JSON response when the hook exits successfully.
        _print_response(None, client=args.client, event=args.event)
    return 0


def _print_response(response: Mapping[str, Any] | None, *, client: str, event: str) -> None:
    if response is None:
        if client == "codex" and event == "stop":
            sys.stdout.write("{}\n")
        return
    try:
        json.dump(response, sys.stdout, ensure_ascii=False)
        sys.stdout.write("\n")
    except Exception:
        if client == "codex" and event == "stop":
            # Keep the Codex contract even if serializing an unexpected
            # response object fails.
            sys.stdout.write("{}\n")


if __name__ == "__main__":
    raise SystemExit(_main())
