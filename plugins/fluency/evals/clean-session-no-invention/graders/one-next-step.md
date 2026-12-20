---
type: llm
weight: 1
---

Look at the review's closing recommendation for the next session (a "Next session" section or its equivalent).
Offers to run a command afterwards (such as `/memory:learn` or `/dev-workflow:quiz`) are not recommendations and
do not count.

PASS if it gives at most one thing to do differently next session (one action, possibly with an example), or
says to keep the same approach.
FAIL if it gives two or more separate actions, as a list or joined with "and".
