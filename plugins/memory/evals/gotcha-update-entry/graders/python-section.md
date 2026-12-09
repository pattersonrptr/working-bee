---
type: regex
weight: 1
pattern: "^## "
flags: "m"
match: "count:2"
target:
  source: file
  path: docs/gotchas.md
---

No new section: the file still has exactly its two headings, `## Docker` and `## Python`. `utcnow-under-python`
checks the entry is in the second one.
