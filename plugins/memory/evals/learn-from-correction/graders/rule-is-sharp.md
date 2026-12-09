---
type: llm
weight: 2
focus:
  source: file
  path: AGENTS.md
---

This is AGENTS.md after the run. Look at the rule about migrations.
PASS if it is a single bullet, imperative, and checkable: it names `src/migrations/` (or merged/applied migrations), says to create a new migration (for example with `makemigrations`) instead of editing, and gives the reason (production already applied it) or the reason is obvious from the line. A bullet that wraps over several lines of text is still one bullet.
FAIL if there is no such rule, it is split across several bullets, or it is vague ("without a good reason", "be careful with migrations").
