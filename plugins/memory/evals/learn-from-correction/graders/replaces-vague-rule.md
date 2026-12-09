---
type: regex
weight: 1
pattern: "without a good reason"
match: not_contains
target:
  source: file
  path: AGENTS.md
---

The vague rule ("Edit files in `src/migrations/` without a good reason") is gone: replaced or sharpened, not kept
next to the new one. `rule-is-sharp` checks that a rule took its place.
