# Recommended Settings Reference

## Settings File Priority

```
1. Managed settings (highest)    /Library/Application Support/ClaudeCode/managed-settings.json
2. CLI arguments
3. Local project                 .claude/settings.local.json
4. Shared project                .claude/settings.json
5. User global (lowest)          ~/.claude/settings.json
```

## Wildcard Notation

### Bash Permissions

```json
"Bash(npm run build)"       // Exact match
"Bash(npm run test:*)"      // Prefix match (trailing wildcard)
"Bash(npm *)"               // Middle wildcard
"Bash(* install)"           // Suffix match
```

### Read/Edit Permissions

```json
"Read(//Users/alice/**)"    // Absolute path (starts with //)
"Read(~/Documents/*.pdf)"   // Home directory (starts with ~)
"Edit(src/**/*.ts)"         // Relative path (relative to settings.json)
"Edit(**)"                  // Everything in additionalDirectories
```

### MCP Permissions

```json
"mcp__puppeteer__*"         // All tools from a server
"mcp__puppeteer__navigate"  // Specific tool only
```

## Recommended Global Settings

> **Note**: This is a reference example. Customize according to your environment and security requirements.

```json
{
  "permissions": {
    "allow": [
      "Edit(**)",
      "Grep(**)",
      "Glob(**)",
      "LS(**)",
      "Bash(git add:*)",
      "Bash(git mv:*)",
      "Bash(git rm:*)",
      "Bash(git stash:*)",
      "Bash(git commit:*)",
      "Bash(git checkout:*)",
      "Bash(git diff:*)",
      "Bash(git log:*)",
      "Bash(git show:*)",
      "Bash(git status:*)",
      "Bash(git branch:*)",
      "Bash(git remote:*)",
      "Bash(git tag:*)",
      "Bash(git describe:*)",
      "Bash(git rev-parse:*)",
      "Bash(git ls-files:*)",
      "Bash(git ls-tree:*)",
      "Bash(git cat-file:*)",
      "Bash(git blame:*)",
      "Bash(git shortlog:*)",
      "Bash(git reflog:*)",
      "Bash(git config:*)",
      "Bash(ls:*)",
      "Bash(tree:*)",
      "Bash(cat:*)",
      "Bash(head:*)",
      "Bash(tail:*)",
      "Bash(less:*)",
      "Bash(wc:*)",
      "Bash(file:*)",
      "Bash(stat:*)",
      "Bash(du:*)",
      "Bash(df:*)",
      "Bash(find:*)",
      "Bash(grep:*)",
      "Bash(xargs:*)",
      "Bash(sort:*)",
      "Bash(uniq:*)",
      "Bash(cut:*)",
      "Bash(diff:*)",
      "Bash(cmp:*)",
      "Bash(jq:*)",
      "Bash(yq:*)",
      "Bash(awk:*)",
      "Bash(sed:*)",
      "Bash(tr:*)",
      "Bash(pwd:*)",
      "Bash(which:*)",
      "Bash(whereis:*)",
      "Bash(type:*)",
      "Bash(echo:*)",
      "Bash(date:*)",
      "Bash(whoami:*)",
      "Bash(id:*)",
      "Bash(uname:*)",
      "Bash(hostname:*)",
      "Bash(uptime:*)",
      "Bash(ps:*)",
      "Bash(lsof:*)",
      "Bash(md5:*)",
      "Bash(shasum:*)",
      "Bash(gh pr:*)",
      "Bash(gh issue:*)",
      "Bash(gh api:*)",
      "Bash(docker ps:*)",
      "Bash(docker system:*)",
      "WebSearch"
    ],
    "deny": [
      // OS-specific paths - uncomment as needed:
      // macOS: "Read(~/Library/**)", "Edit(~/Library/**)"
      // Linux: "Read(~/.config/**)", "Edit(~/.config/**)"
      // Windows: "Read(C:/Users/*/AppData/**)", "Edit(C:/Users/*/AppData/**)"

      // Cloud storage - uncomment if applicable:
      // "Read(~/Dropbox/**)", "Edit(~/Dropbox/**)"
      // "Read(~/Google Drive/**)", "Edit(~/Google Drive/**)"
      // "Read(~/OneDrive/**)", "Edit(~/OneDrive/**)"

      "Read(//etc/**)",
      "Edit(//etc/**)",
      "Bash(su:*)",
      "Bash(sudo:*)",
      "Bash(passwd:*)",
      "Bash(history:*)",
      "Bash(env:*)",
      "Bash(printenv:*)",
      "Bash(rsync:*)",
      "Bash(scp:*)",
      "Bash(sftp:*)",
      "Bash(socat:*)",
      "Bash(ssh:*)",
      "Bash(nc:*)",
      "Bash(ncat:*)",
      "Bash(netcat:*)",
      "Bash(nmap:*)",
      "Bash(git push:*)"
    ]
  }
}
```

> **Note**: `additionalDirectories` is omitted as it's environment-specific. Configure based on your workflow.

## Project-Specific Settings Examples

### Java/Gradle Project

```json
{
  "permissions": {
    "allow": [
      "Bash(./gradlew:*)",
      "Bash(mysql:*)"
    ]
  }
}
```

### Node.js Project

```json
{
  "permissions": {
    "allow": [
      "Bash(npm:*)",
      "Bash(npx:*)",
      "Bash(yarn:*)"
    ]
  }
}
```

### Python Project

```json
{
  "permissions": {
    "allow": [
      "Bash(python:*)",
      "Bash(python3:*)",
      "Bash(pip:*)",
      "Bash(pip3:*)",
      "Bash(pytest:*)"
    ]
  }
}
```

## curl/wget Handling

| Choice | Setting | Reason |
|--------|---------|--------|
| deny (recommended) | Include in deny list | WebFetch tool available, safer |
| allow | Move to allow list | When needed for external API testing |

## Notes

- Local settings take precedence over global, be aware of conflicts
- Settings changes require a new session to take effect
- Keep project local.json empty (prevent accumulation)
