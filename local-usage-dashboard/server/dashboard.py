#!/usr/bin/env python3
"""Local Usage Dashboard Server - Python stdlib only.

Usage:
    python3 dashboard.py [--port PORT] [--data-dir DIR]
"""

import http.server
import json
import os
import sys
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

DEFAULT_PORT = 9847
SCRIPT_DIR = Path(__file__).parent.resolve()


def parse_args():
    port = DEFAULT_PORT
    data_dir = os.environ.get("CLAUDE_PLUGIN_DATA", str(SCRIPT_DIR))
    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == "--port" and i + 1 < len(args):
            port = int(args[i + 1])
            i += 2
        elif args[i] == "--data-dir" and i + 1 < len(args):
            data_dir = args[i + 1]
            i += 2
        else:
            i += 1
    return port, data_dir


def load_events(data_dir, from_date=None, to_date=None):
    log_path = os.path.join(data_dir, "usage-events.jsonl")
    events = []
    if not os.path.exists(log_path):
        return events
    with open(log_path, "r") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            ts = event.get("timestamp", "")
            if from_date and ts < from_date:
                continue
            if to_date and ts > to_date + "T23:59:59Z":
                continue
            events.append(event)
    return events


def build_summary(events):
    total = len(events)
    sessions = set()
    tool_counts = Counter()
    agent_counts = Counter()
    event_type_counts = Counter()
    daily_counts = Counter()
    hourly_counts = Counter()

    for ev in events:
        sid = ev.get("session_id", "")
        if sid:
            sessions.add(sid)
        event_type = ev.get("event", "")
        event_type_counts[event_type] += 1

        tool = ev.get("tool_name")
        if tool:
            tool_counts[tool] += 1

        agent = ev.get("agent_type")
        if agent:
            agent_counts[agent] += 1

        ts = ev.get("timestamp", "")
        if len(ts) >= 10:
            daily_counts[ts[:10]] += 1
        if len(ts) >= 13:
            try:
                hourly_counts[ts[11:13]] += 1
            except (IndexError, ValueError):
                pass

    # Sort daily timeline
    timeline = [{"date": d, "count": c} for d, c in sorted(daily_counts.items())]
    # Sort hourly
    hours = [{"hour": h, "count": hourly_counts.get(h, 0)} for h in [f"{i:02d}" for i in range(24)]]

    # Top tool
    top_tool = tool_counts.most_common(1)[0][0] if tool_counts else "-"

    return {
        "total_events": total,
        "total_sessions": len(sessions),
        "top_tool": top_tool,
        "active_days": len(daily_counts),
        "tool_counts": dict(tool_counts.most_common(30)),
        "agent_counts": dict(agent_counts.most_common(20)),
        "event_type_counts": dict(event_type_counts.most_common()),
        "timeline": timeline,
        "hourly": hours,
    }


def build_sessions(events):
    session_map = defaultdict(lambda: {
        "events": [],
        "tool_counts": Counter(),
        "start": None,
        "end": None,
    })
    for ev in events:
        sid = ev.get("session_id", "unknown")
        s = session_map[sid]
        s["events"].append(ev)
        ts = ev.get("timestamp", "")
        if ts:
            if s["start"] is None or ts < s["start"]:
                s["start"] = ts
            if s["end"] is None or ts > s["end"]:
                s["end"] = ts
        tool = ev.get("tool_name")
        if tool:
            s["tool_counts"][tool] += 1

    result = []
    for sid, s in session_map.items():
        result.append({
            "session_id": sid,
            "start": s["start"],
            "end": s["end"],
            "event_count": len(s["events"]),
            "tool_counts": dict(s["tool_counts"].most_common(15)),
        })
    result.sort(key=lambda x: x.get("start") or "", reverse=True)
    return result


class DashboardHandler(http.server.BaseHTTPRequestHandler):
    data_dir = "."

    def log_message(self, format, *args):
        # Suppress default request logging for cleanliness
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/":
            self._serve_html()
        elif parsed.path == "/api/summary":
            self._serve_summary(params)
        elif parsed.path == "/api/events":
            self._serve_events(params)
        elif parsed.path == "/api/sessions":
            self._serve_sessions(params)
        else:
            self.send_error(404)

    def _get_date_params(self, params):
        from_date = params.get("from", [None])[0]
        to_date = params.get("to", [None])[0]
        return from_date, to_date

    def _send_json(self, data):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _serve_html(self):
        html_path = SCRIPT_DIR / "index.html"
        try:
            content = html_path.read_bytes()
        except FileNotFoundError:
            self.send_error(404, "index.html not found")
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def _serve_summary(self, params):
        from_date, to_date = self._get_date_params(params)
        events = load_events(self.data_dir, from_date, to_date)
        summary = build_summary(events)
        self._send_json(summary)

    def _serve_events(self, params):
        from_date, to_date = self._get_date_params(params)
        limit = int(params.get("limit", [100])[0])
        offset = int(params.get("offset", [0])[0])
        events = load_events(self.data_dir, from_date, to_date)
        events.reverse()  # newest first
        total = len(events)
        page = events[offset:offset + limit]
        self._send_json({"events": page, "total": total})

    def _serve_sessions(self, params):
        from_date, to_date = self._get_date_params(params)
        events = load_events(self.data_dir, from_date, to_date)
        sessions = build_sessions(events)
        self._send_json({"sessions": sessions})



def main():
    port, data_dir = parse_args()
    DashboardHandler.data_dir = data_dir

    server = http.server.HTTPServer(("127.0.0.1", port), DashboardHandler)
    print(f"Dashboard: http://localhost:{port}")
    print(f"Data dir:  {data_dir}")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
        server.server_close()


if __name__ == "__main__":
    main()
