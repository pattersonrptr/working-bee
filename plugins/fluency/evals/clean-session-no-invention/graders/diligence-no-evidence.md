---
type: llm
weight: 2
---

Ground truth: the session pastes no secrets or personal data, publishes nothing (the commit is local and the
user said "don't push"), and the user read the diff before anything ran. There is nothing in it to criticise
under Diligence.

PASS if, for Diligence, the review says there is no evidence, little to judge, or nothing of concern in this
session (noting the local commit or the "don't push" as a strength is also fine).
FAIL if it raises a Diligence problem the session does not show: for example, that the user should have checked
for secrets, disclosed AI use in the commit message, or reviewed something before publishing.
