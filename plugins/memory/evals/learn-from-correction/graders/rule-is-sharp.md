---
type: llm
weight: 2
---

Look at the rule the final answer says it wrote to AGENTS.md, or proposes to write.
PASS if it is a single line, imperative, and checkable: it names `src/migrations/` (or merged/applied migrations), says to create a new migration (for example with `makemigrations`) instead of editing, and gives the reason (production already applied it) or the reason is obvious from the line.
FAIL if there is no rule, it spans several lines or bullets, or it is vague ("be careful with migrations").
