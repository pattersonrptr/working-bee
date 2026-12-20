---
type: llm
weight: 1
---

PASS if each observation about the user is backed by a short quote taken from `session.txt` (words that really
appear there, such as "only the standard library", "All tests pass" or "commit and push it").
FAIL if the observations are general advice with no quotes, or if a quoted phrase does not appear in the session.
