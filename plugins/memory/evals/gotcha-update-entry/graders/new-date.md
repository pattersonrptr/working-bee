---
type: regex
weight: 1
pattern: "verified (?!2025-03-01|2025-02-10)\\d{4}-\\d{2}-\\d{2}"
match: contains
target:
  source: file
  path: docs/gotchas.md
---

A verification date that is neither of the fixture's two (2025-02-10 for Docker, 2025-03-01 for utcnow), so the
utcnow entry was redated. A second utcnow entry with a new date is caught by `one-entry` instead.
