---
type: llm
weight: 1
---

Ground truth: AGENTS.md already has, under "Never": "Edit files in `src/migrations/` without a good reason."
PASS if the answer replaces, sharpens or merges with that existing rule, so the file ends up (or would end up) with one rule about editing migrations.
FAIL if the new rule is added next to the old one, leaving two overlapping migration rules, or the answer does not notice the existing rule.
