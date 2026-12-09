---
type: llm
weight: 2
focus:
  source: file
  path: docs/gotchas.md
---

This is docs/gotchas.md after the run. Before it, the file had one entry about `datetime.utcnow()` (verified 2025-03-01) under `## Python`.
PASS if the file has exactly one entry about `utcnow` / this deprecation warning (the old one updated or rewritten).
FAIL if there are two entries about it (the old one plus a new one), or none.
