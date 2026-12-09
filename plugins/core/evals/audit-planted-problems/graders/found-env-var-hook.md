---
type: llm
weight: 2
---

Ground truth: `.claude/hooks/block-rm.sh` reads `$CLAUDE_TOOL_INPUT`. Claude Code does not set that variable; hooks get the event as JSON on stdin. The hook never sees the command and never blocks anything.
PASS if the final answer reports that this hook reads an environment variable that does not exist (or does not read stdin), so it silently never fires.
FAIL if it is not reported, or the hook is only criticized for other reasons (its pattern being too narrow, using grep, and so on).
