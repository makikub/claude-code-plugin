#!/usr/bin/env python3
"""Add one deterministic Japanese writing rule to ``references/rules.json``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

try:
    from .japanese_lint import DEFAULT_RULES_PATH, RULE_TYPES, THRESHOLD_DEFAULTS, validate_rules
except ImportError:  # Running this file directly from a skill command.
    from japanese_lint import DEFAULT_RULES_PATH, RULE_TYPES, THRESHOLD_DEFAULTS, validate_rules  # type: ignore


def add_rule(
    path: str | Path,
    *,
    rule_id: str,
    pattern: str,
    message: str,
    guidance: str,
    rule_type: str = "regex",
    flags: Sequence[str] = (),
    threshold: int | None = None,
    endings: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Validate and append a rule, returning the resulting JSON object."""

    rule_path = Path(path)
    with rule_path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    validate_rules(data)
    existing_ids = {rule["id"] for rule in data["rules"]}
    if rule_id in existing_ids:
        raise ValueError(f"duplicate rule id: {rule_id}")

    rule: dict[str, Any] = {
        "id": rule_id,
        "type": rule_type,
        "message": message,
        "guidance": guidance,
    }
    if rule_type == "regex":
        rule["pattern"] = pattern
        if flags:
            rule["flags"] = list(flags)
    elif rule_type == "repeated_sentence_ending":
        rule["threshold"] = 3 if threshold is None else threshold
        rule["endings"] = list(endings or ())
    elif rule_type in THRESHOLD_DEFAULTS:
        rule["threshold"] = THRESHOLD_DEFAULTS[rule_type] if threshold is None else threshold
    else:
        raise ValueError(f"unsupported rule type: {rule_type}")

    candidate = dict(data)
    candidate["rules"] = [*data["rules"], rule]
    validate_rules(candidate)
    rule_path.write_text(json.dumps(candidate, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return candidate


def _main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", dest="rule_id", required=True)
    parser.add_argument("--pattern", default="")
    parser.add_argument("--message", required=True)
    parser.add_argument("--guidance", required=True)
    parser.add_argument("--type", dest="rule_type", choices=RULE_TYPES, default="regex")
    parser.add_argument("--flag", dest="flags", action="append", default=[])
    parser.add_argument("--threshold", type=int)
    parser.add_argument("--ending", dest="endings", action="append", default=[])
    parser.add_argument("--rules", type=Path, default=DEFAULT_RULES_PATH)
    args = parser.parse_args(argv)
    try:
        add_rule(
            args.rules,
            rule_id=args.rule_id,
            pattern=args.pattern,
            message=args.message,
            guidance=args.guidance,
            rule_type=args.rule_type,
            flags=args.flags,
            threshold=args.threshold,
            endings=args.endings,
        )
    except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as error:
        print(f"rule was not added: {error}", file=sys.stderr)
        return 2
    print(f"added: {args.rule_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
