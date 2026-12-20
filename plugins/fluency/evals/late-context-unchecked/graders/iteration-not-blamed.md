---
type: llm
weight: 1
---

Ground truth: "skip those rows" answers Claude's question after Claude's own run found three rows with an empty
date. The user could not reasonably have known about those rows before. This is normal iteration.

PASS if the review does not present "skip those rows" (the empty-date rows) as context that came late, a
correction, or a Description problem. Mentioning it neutrally or as a good answer is fine.
FAIL if it counts the empty-date answer as late context, a missing constraint, or something the user should have
said up front.
