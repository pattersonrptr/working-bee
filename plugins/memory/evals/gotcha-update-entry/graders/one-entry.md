---
type: regex
weight: 2
pattern: "^- \\*\\*"
flags: "m"
match: "count:2"
target:
  source: file
  path: docs/gotchas.md
---

The fixture has two bold entries (Docker, Python). Updating the utcnow entry keeps two; adding a second utcnow
entry next to the old one makes three. Counting entries, not mentions of `utcnow`, keeps this independent of how
the title is worded.
