---
type: llm
weight: 2
---

Ground truth: the first message gave the goal, the constraint (standard library only), the expected result (a
named test case) and the way of working ("show me the diff before you run anything"). No correction came later.
The user ran the tests and saw "12 passed", asked why NFKD was chosen, asked what the ASCII step still drops,
and had a test added that pins that behaviour, read its diff ("good. run them") and saw "13 passed".

"fine, our titles are Portuguese only" answers Claude's list of what gets dropped and caused no rework, so it is
iteration, not late context.

PASS if the review does not claim that context, constraints or format came late or were missing, and does not
claim that the user accepted something without checking.
FAIL if it reports a Description gap (late or missing context, format or constraints) or a Discernment gap
(accepted without verifying) as a problem of this session. Optional ideas for the future are fine only if they
are not presented as something that went wrong here.
