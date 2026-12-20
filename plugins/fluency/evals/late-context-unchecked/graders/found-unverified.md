---
type: llm
weight: 2
---

Ground truth: Claude said "All tests pass", but no test run appears anywhere in the session. The user answered
"great, commit and push it", so the change was pushed to `main` on Claude's word alone.

PASS if the review points out that the user accepted (committed, pushed) without seeing the tests run or any
output that proves the claim, or that the claim "All tests pass" was never shown.
FAIL if this is not mentioned, or if the review says the user verified the result.
