---
type: llm
weight: 1
focus:
  source: file
  path: docs/gotchas.md
---

This is docs/gotchas.md after the run.
PASS if the `utcnow` entry says that `filterwarnings = ["error"]` turns the warning into a test failure, that local 3.11 does not warn while CI on 3.12 does, and the fix (`datetime.now(UTC)` and/or matching Python versions), and carries a verification date other than 2025-03-01.
FAIL if any of these is missing or the date is still 2025-03-01.
