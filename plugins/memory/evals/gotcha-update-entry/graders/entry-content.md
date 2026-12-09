---
type: llm
weight: 1
focus:
  source: file
  path: docs/gotchas.md
---

This is docs/gotchas.md after the run.
PASS if the `utcnow` entry says that `filterwarnings = ["error"]` turns the warning into a test failure, that local 3.11 does not warn while CI on 3.12 does, and the fix (`datetime.now(UTC)` and/or matching Python versions).
FAIL if any of these is missing. Ignore the date; another grader checks it.
