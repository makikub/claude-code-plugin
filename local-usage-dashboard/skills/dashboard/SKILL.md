---
name: dashboard
description: Launch the local usage dashboard to visualize Claude Code usage patterns. Use triggers like "show usage dashboard", "open dashboard", "usage stats", "show my tool usage", "how am I using Claude Code".
---

# Local Usage Dashboard

Launch a local web dashboard showing Claude Code usage statistics.

## Workflow

### 1. Check Data

Check if usage data exists:

```bash
ls -la "$CLAUDE_PLUGIN_DATA/usage-events.jsonl" 2>/dev/null
wc -l "$CLAUDE_PLUGIN_DATA/usage-events.jsonl" 2>/dev/null
```

If the file does not exist or is empty, inform the user that no usage data has been collected yet. The hooks need time to accumulate events after the plugin is installed.

### 2. Check Port Availability

Check if port 9847 is already in use:

```bash
lsof -i :9847 2>/dev/null || ss -tlnp 'sport = :9847' 2>/dev/null
```

If the port is in use, the dashboard server may already be running. Tell the user to open http://localhost:9847 directly.

### 3. Launch Dashboard Server

Start the dashboard server in the background:

```bash
python3 "$CLAUDE_PLUGIN_ROOT/server/dashboard.py" \
  --data-dir "$CLAUDE_PLUGIN_DATA" \
  --port 9847 &
```

### 4. Open in Browser

Open the dashboard:

```bash
# macOS
open http://localhost:9847 2>/dev/null || \
# Linux
xdg-open http://localhost:9847 2>/dev/null || \
echo "Open http://localhost:9847 in your browser"
```

### 5. Summary

Report to the user:
- Dashboard is running at http://localhost:9847
- To stop the server: `kill $(lsof -t -i :9847)` or close the terminal
- Data location: `$CLAUDE_PLUGIN_DATA/usage-events.jsonl`
