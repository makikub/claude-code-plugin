#!/usr/bin/env python3
"""Claude Code hook script: log usage events to JSONL."""

import sys
import json
import os
from datetime import datetime, timezone


def main():
    data_dir = os.environ.get("CLAUDE_PLUGIN_DATA", "/tmp/claude-usage-dashboard")
    os.makedirs(data_dir, exist_ok=True)
    log_path = os.path.join(data_dir, "usage-events.jsonl")

    raw = sys.stdin.read()
    event = json.loads(raw)

    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "session_id": event.get("session_id", ""),
        "event": event.get("hook_event_name", ""),
        "tool_name": event.get("tool_name"),
        "tool_input": event.get("tool_input"),
        "agent_type": event.get("agent_type"),
        "cwd": event.get("cwd", ""),
    }

    # Truncate large tool_input values to prevent log bloat
    if record["tool_input"] and isinstance(record["tool_input"], dict):
        truncated = {}
        for k, v in record["tool_input"].items():
            if isinstance(v, str) and len(v) > 500:
                truncated[k] = v[:500] + "...[truncated]"
            else:
                truncated[k] = v
        record["tool_input"] = truncated

    # Strip None values for compact JSONL
    record = {k: v for k, v in record.items() if v is not None}

    with open(log_path, "a") as f:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass  # Never block Claude Code
