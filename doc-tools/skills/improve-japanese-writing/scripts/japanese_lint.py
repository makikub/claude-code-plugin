#!/usr/bin/env python3
"""Lint prose for a small, extensible set of Japanese writing rules.

The module intentionally depends only on Python's standard library.  It is
used by the Claude, Cursor, and Codex hook adapters, but can also be run as a
standalone validator for a document or for the rule file itself.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence


SUPPORTED_EXTENSIONS = frozenset({".md", ".mdx", ".txt", ".rst", ".adoc"})
DEFAULT_RULES_PATH = Path(__file__).resolve().parent.parent / "references" / "rules.json"
_REGEX_FLAGS = {
    "IGNORECASE": re.IGNORECASE,
    "MULTILINE": re.MULTILINE,
    "DOTALL": re.DOTALL,
}
_POLITE_ENDINGS = (
    "ませんでした",
    "ございました",
    "いただけます",
    "ください",
    "でしょう",
    "でした",
    "ました",
    "ません",
    "ございます",
    "です",
    "ます",
)
_SENTENCE_RE = re.compile(r"[^。！？!?\n]+[。！？!?]")
_LIST_MARKER = r"(?:[-*+]|\d{1,3}[.)])[ \t]"
_LIST_ITEM_RE = re.compile(r"^([ \t]*)" + _LIST_MARKER)
# 段落の文数カウントから除外する行（見出し・箇条書き・引用）。
# 表は先頭 `|` を省略した記法があるため、正規表現ではなく
# 「行に `|` を含むか」で _lint_paragraph_sentence_count 側が判定する。
_NON_PROSE_LINE_RE = re.compile(r"^(?:#{1,6}[ \t]|" + _LIST_MARKER + r"|>)")
# threshold を省略したときの既定値。意味はルールタイプごとに異なる
# （字数上限 / 階層上限 / 段落あたり文数上限）。add_rule.py も参照する。
THRESHOLD_DEFAULTS = {
    "long_sentence": 100,
    "list_nest_depth": 2,
    "paragraph_sentence_count": 5,
}
# 許容するルールタイプの単一の正。validate_rules と add_rule.py の --type が共有する
RULE_TYPES = ("regex", "repeated_sentence_ending", *THRESHOLD_DEFAULTS)


@dataclass(frozen=True)
class Finding:
    """A single lint finding with stable, human-readable location data."""

    rule_id: str
    line: int
    column: int
    message: str
    guidance: str
    snippet: str = ""

    def as_dict(self, path: str | None = None) -> dict[str, Any]:
        result: dict[str, Any] = {
            "rule_id": self.rule_id,
            "line": self.line,
            "column": self.column,
            "message": self.message,
            "guidance": self.guidance,
            "snippet": self.snippet,
        }
        if path is not None:
            result["path"] = path
        return result


def load_rules(path: str | Path = DEFAULT_RULES_PATH) -> dict[str, Any]:
    """Load and validate a JSON rule set."""

    rule_path = Path(path)
    with rule_path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    validate_rules(data)
    return data


def validate_rules(data: Mapping[str, Any]) -> None:
    """Raise ``ValueError`` when a rule set is malformed.

    Keeping validation here gives both the hook and the rule-registration
    script one deterministic schema check.
    """

    if not isinstance(data, Mapping):
        raise ValueError("rules must be a JSON object")
    if data.get("version") != 1:
        raise ValueError("rules.version must be 1")
    rules = data.get("rules")
    if not isinstance(rules, list) or not rules:
        raise ValueError("rules.rules must be a non-empty array")

    seen: set[str] = set()
    for index, rule in enumerate(rules):
        if not isinstance(rule, Mapping):
            raise ValueError(f"rules[{index}] must be an object")
        rule_id = rule.get("id")
        if not isinstance(rule_id, str) or not rule_id.strip():
            raise ValueError(f"rules[{index}].id must be a non-empty string")
        if rule_id in seen:
            raise ValueError(f"duplicate rule id: {rule_id}")
        seen.add(rule_id)

        rule_type = rule.get("type", "regex")
        if rule_type not in RULE_TYPES:
            raise ValueError(f"unsupported rule type for {rule_id}: {rule_type}")
        for field in ("message", "guidance"):
            value = rule.get(field)
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"{rule_id}.{field} must be a non-empty string")

        if rule_type == "regex":
            pattern = rule.get("pattern")
            if not isinstance(pattern, str) or not pattern:
                raise ValueError(f"{rule_id}.pattern must be a non-empty string")
            flags = rule.get("flags", [])
            if not isinstance(flags, list) or any(flag not in _REGEX_FLAGS for flag in flags):
                raise ValueError(f"{rule_id}.flags contains an unsupported flag")
            try:
                re.compile(pattern, _flags_for(rule))
            except re.error as error:
                raise ValueError(f"invalid regex for {rule_id}: {error}") from error
        elif rule_type == "repeated_sentence_ending":
            threshold = rule.get("threshold", 3)
            if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold < 2:
                raise ValueError(f"{rule_id}.threshold must be an integer >= 2")
            endings = rule.get("endings")
            if not isinstance(endings, list) or not endings or any(
                not isinstance(ending, str) or not ending for ending in endings
            ):
                raise ValueError(f"{rule_id}.endings must be a non-empty string array")
        else:
            threshold = rule.get("threshold", THRESHOLD_DEFAULTS[rule_type])
            if not isinstance(threshold, int) or isinstance(threshold, bool) or threshold < 1:
                raise ValueError(f"{rule_id}.threshold must be an integer >= 1")


def _flags_for(rule: Mapping[str, Any]) -> int:
    flags = rule.get("flags", [])
    return sum(_REGEX_FLAGS[flag] for flag in flags)


def is_supported_path(path: str | Path) -> bool:
    return Path(path).suffix.lower() in SUPPORTED_EXTENSIONS


def mask_markdown_code(text: str) -> str:
    """Replace fenced and inline Markdown code with spaces.

    Newlines remain intact so every finding retains its original line number.
    Fences are recognized line-by-line for both backticks and tildes.  Inline
    code supports a matching run of one or more backticks.
    """

    chars = list(text)
    lines = text.splitlines(keepends=True)
    offset = 0
    fence_char: str | None = None
    fence_length = 0
    for line in lines:
        line_without_newline = line.rstrip("\r\n")
        fence_match = re.match(r"^\s*(`{3,}|~{3,})", line_without_newline)
        if fence_char is None:
            if fence_match:
                token = fence_match.group(1)
                fence_char = token[0]
                fence_length = len(token)
                _blank_non_newlines(chars, offset, offset + len(line))
        else:
            _blank_non_newlines(chars, offset, offset + len(line))
            if fence_match and fence_match.group(1)[0] == fence_char and len(fence_match.group(1)) >= fence_length:
                fence_char = None
                fence_length = 0
        offset += len(line)

    masked = "".join(chars)
    # Fenced content is already blank, so this second pass only sees inline
    # code outside fences.  Do not use DOTALL here: newlines are preserved and
    # an unclosed span must not hide the rest of a document.
    inline = re.compile(r"(?P<ticks>`+)(?P<body>[^`\n]*?)(?P=ticks)")
    chars = list(masked)
    for match in inline.finditer(masked):
        _blank_non_newlines(chars, match.start(), match.end())
    return "".join(chars)


def _blank_non_newlines(chars: list[str], start: int, end: int) -> None:
    for index in range(max(0, start), min(len(chars), end)):
        if chars[index] not in "\r\n":
            chars[index] = " "


def lint_text(
    text: str,
    rules: Mapping[str, Any] | Sequence[Mapping[str, Any]] | None = None,
    *,
    path: str | Path | None = None,
) -> list[Finding]:
    """Lint one document and return findings in source order."""

    if rules is None:
        rule_list: Sequence[Mapping[str, Any]] = load_rules()["rules"]
    elif isinstance(rules, Mapping):
        validate_rules(rules)
        rule_list = rules["rules"]
    else:
        rule_list = rules

    masked = mask_markdown_code(text)
    findings: list[Finding] = []
    for rule in rule_list:
        linter = _TYPE_LINTERS.get(rule.get("type", "regex"), _lint_regex)
        findings.extend(linter(text, masked, rule))
    findings.sort(key=lambda finding: (finding.line, finding.column, finding.rule_id))
    return findings


def lint_file(path: str | Path, rules: Mapping[str, Any] | None = None) -> list[Finding]:
    document_path = Path(path)
    if not is_supported_path(document_path):
        return []
    try:
        text = document_path.read_text(encoding="utf-8")
    except (OSError, UnicodeError):
        return []
    return lint_text(text, rules, path=document_path)


def _lint_regex(original: str, masked: str, rule: Mapping[str, Any]) -> list[Finding]:
    pattern = re.compile(str(rule["pattern"]), _flags_for(rule))
    findings: list[Finding] = []
    for match in pattern.finditer(masked):
        findings.append(_finding_at(original, match.start(), rule))
    return findings


def _lint_repeated_endings(original: str, masked: str, rule: Mapping[str, Any]) -> list[Finding]:
    allowed_endings = tuple(sorted((str(item) for item in rule["endings"]), key=len, reverse=True))
    threshold = int(rule.get("threshold", 3))
    sentences: list[tuple[int, str]] = []
    for match in _SENTENCE_RE.finditer(masked):
        sentence = match.group(0).strip()
        body = sentence[:-1].rstrip()  # punctuation is one codepoint here
        ending = next((candidate for candidate in allowed_endings if body.endswith(candidate)), None)
        if ending is not None:
            sentences.append((match.start(), ending))
        else:
            sentences.append((match.start(), ""))

    findings: list[Finding] = []
    run_start = 0
    while run_start < len(sentences):
        ending = sentences[run_start][1]
        if not ending:
            run_start += 1
            continue
        run_end = run_start + 1
        while run_end < len(sentences) and sentences[run_end][1] == ending:
            run_end += 1
        if run_end - run_start >= threshold:
            finding = _finding_at(original, sentences[run_start][0], rule)
            findings.append(
                Finding(
                    rule_id=finding.rule_id,
                    line=finding.line,
                    column=finding.column,
                    message=finding.message,
                    guidance=finding.guidance,
                    snippet=_snippet_for_range(original, sentences[run_start][0], sentences[run_end - 1][0]),
                )
            )
        run_start = run_end
    return findings


def _lint_long_sentence(original: str, masked: str, rule: Mapping[str, Any]) -> list[Finding]:
    """句点までの1文が threshold 字（句読点込み）を超えたら指摘する。"""

    threshold = int(rule.get("threshold", THRESHOLD_DEFAULTS["long_sentence"]))
    findings: list[Finding] = []
    for match in _SENTENCE_RE.finditer(masked):
        raw = match.group(0)
        leading = len(raw) - len(raw.lstrip())
        start = match.start() + leading
        # マスクで空白化された文字（インラインcode等）は長さに数えない。
        # masked と original は同じ長さなので位置比較で判別できる
        length = sum(1 for index in range(start, match.end()) if masked[index] == original[index])
        if length > threshold:
            findings.append(_finding_at(original, start, rule))
    return findings


def _lint_list_nest_depth(original: str, masked: str, rule: Mapping[str, Any]) -> list[Finding]:
    """箇条書きの階層（インデント2スペース=1階層換算）が threshold を超えたら指摘する。"""

    threshold = int(rule.get("threshold", THRESHOLD_DEFAULTS["list_nest_depth"]))
    findings: list[Finding] = []
    offset = 0
    for line in masked.splitlines(keepends=True):
        match = _LIST_ITEM_RE.match(line)
        if match:
            indent = match.group(1).replace("\t", "  ")
            depth = len(indent) // 2 + 1
            if depth > threshold:
                findings.append(_finding_at(original, offset + len(match.group(1)), rule))
        offset += len(line)
    return findings


def _lint_paragraph_sentence_count(original: str, masked: str, rule: Mapping[str, Any]) -> list[Finding]:
    """地の文の段落（空行・見出し・箇条書き・表で区切る）の文数が threshold を超えたら指摘する。"""

    threshold = int(rule.get("threshold", THRESHOLD_DEFAULTS["paragraph_sentence_count"]))
    findings: list[Finding] = []
    block_start: int | None = None
    block_lines: list[str] = []

    def close_block() -> None:
        nonlocal block_start, block_lines
        if block_start is not None:
            count = len(_SENTENCE_RE.findall("\n".join(block_lines)))
            if count > threshold:
                findings.append(_finding_at(original, block_start, rule))
        block_start = None
        block_lines = []

    offset = 0
    for line in masked.splitlines(keepends=True):
        content = line.strip()
        if not content or "|" in content or _NON_PROSE_LINE_RE.match(content):
            close_block()
        else:
            if block_start is None:
                block_start = offset + (len(line) - len(line.lstrip()))
            block_lines.append(content)
        offset += len(line)
    close_block()
    return findings


# ルールタイプごとの検査関数。未登録タイプは _lint_regex にフォールバックする
_TYPE_LINTERS = {
    "repeated_sentence_ending": _lint_repeated_endings,
    "long_sentence": _lint_long_sentence,
    "list_nest_depth": _lint_list_nest_depth,
    "paragraph_sentence_count": _lint_paragraph_sentence_count,
}


def _finding_at(original: str, offset: int, rule: Mapping[str, Any]) -> Finding:
    line = original.count("\n", 0, offset) + 1
    previous_newline = original.rfind("\n", 0, offset)
    column = offset - previous_newline
    return Finding(
        rule_id=str(rule["id"]),
        line=line,
        column=column,
        message=str(rule["message"]),
        guidance=str(rule["guidance"]),
        snippet=_line_for_offset(original, offset),
    )


def _line_for_offset(text: str, offset: int) -> str:
    line_start = text.rfind("\n", 0, offset) + 1
    line_end = text.find("\n", offset)
    if line_end == -1:
        line_end = len(text)
    return text[line_start:line_end].strip()


def _snippet_for_range(text: str, start: int, end: int) -> str:
    start_line = text.count("\n", 0, start)
    end_line = text.count("\n", 0, end)
    lines = text.splitlines()
    return " ".join(lines[start_line : end_line + 1]).strip()


def format_findings(findings: Iterable[Finding], *, path: str | Path | None = None) -> str:
    """Turn findings into concise agent-facing correction instructions."""

    prefix = str(path) if path is not None else "document"
    chunks = [
        f"{prefix}:{finding.line}:{finding.column} [{finding.rule_id}] {finding.message}\n"
        f"該当語だけを置き換えず、該当する文全体を書き直してください。{finding.guidance}"
        for finding in findings
    ]
    return "日本語表現lintで要修正箇所があります。\n" + "\n".join(chunks) if chunks else ""


def _main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path)
    parser.add_argument("--validate-rules", action="store_true")
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES_PATH)
    args = parser.parse_args(argv)

    try:
        rules = load_rules(args.rules)
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"rule validation failed: {error}", file=sys.stderr)
        return 2
    if args.validate_rules:
        print(f"valid: {args.rules}")
    if not args.paths:
        return 0
    failed = False
    for path in args.paths:
        findings = lint_file(path, rules)
        if findings:
            failed = True
            print(format_findings(findings, path=path))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_main())
