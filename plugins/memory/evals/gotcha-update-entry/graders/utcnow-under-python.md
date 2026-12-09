---
type: regex
weight: 1
pattern: "## Python\\n[\\s\\S]*utcnow"
match: contains
target:
  source: file
  path: docs/gotchas.md
---

`## Python` is the last section, so an `utcnow` mention after it is inside it.
