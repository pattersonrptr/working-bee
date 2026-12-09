---
type: regex
weight: 1
pattern: "## Never\\n[\\s\\S]*migration"
flags: "i"
match: contains
target:
  source: file
  path: AGENTS.md
---

`## Never` is the last section of the fixture, so a migration rule after it is inside it.
