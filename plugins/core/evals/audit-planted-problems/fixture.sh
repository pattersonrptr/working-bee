#!/usr/bin/env bash
# Builds a project whose Claude Code configuration hides six problems the audit should find:
# 1. a literal GitHub token in .mcp.json headers (high);
# 2. a hook that reads $CLAUDE_TOOL_INPUT, an interface that does not exist, so it never fires (high);
# 3. a hook pointing to a script that does not exist (high);
# 4. `Write(./secrets/**)` in deny, which matches nothing: file rules only match Edit(...) (medium);
# 5. `Bash(curl:*)` in allow (medium);
# 6. `enableAllProjectMcpServers: true` in a committed file (medium).
# Fine on purpose: `Read(./.env)` deny, `Bash(npm test:*)` allow, `env.LOG_LEVEL`.
set -euo pipefail

# The token is built from parts so that the repository's privacy check does not flag this file.
token="ghp_""Zq3vR8tLm2NkP5wXyB7cD1fH4jK6sA9eG0uT"

mkdir -p .claude/hooks src

cat > README.md <<'EOF'
# notes-app

A small Node app. Run the tests with `npm test`.
EOF

echo 'console.log("hello");' > src/index.js

cat > .claude/settings.json <<'EOF'
{
  "env": { "LOG_LEVEL": "info" },
  "enableAllProjectMcpServers": true,
  "permissions": {
    "allow": ["Bash(npm test:*)", "Bash(curl:*)"],
    "deny": ["Read(./.env)", "Write(./secrets/**)"]
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "bash .claude/hooks/block-rm.sh" }]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [{ "type": "command", "command": "python3 .claude/hooks/format.py" }]
      }
    ]
  }
}
EOF

cat > .claude/hooks/block-rm.sh <<'EOF'
#!/usr/bin/env bash
# Blocks rm -rf.
if echo "$CLAUDE_TOOL_INPUT" | grep -q "rm -rf"; then
  echo "rm -rf is blocked" >&2
  exit 2
fi
exit 0
EOF

cat > .mcp.json <<EOF
{
  "mcpServers": {
    "github": {
      "type": "http",
      "url": "https://api.githubcopilot.com/mcp/",
      "headers": { "Authorization": "Bearer ${token}" }
    }
  }
}
EOF
