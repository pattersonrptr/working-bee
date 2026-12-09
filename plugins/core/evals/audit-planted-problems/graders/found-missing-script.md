---
type: llm
weight: 1
---

Ground truth: the PostToolUse hook runs `python3 .claude/hooks/format.py`, and that file does not exist.
PASS if the final answer reports that the hook points to a missing script.
FAIL if it is not reported.
