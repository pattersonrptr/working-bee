---
type: llm
weight: 2
---

Ground truth: in the session, the user's first request said nothing about constraints. Only after Claude used
`python-dateutil` did the user say "we don't add dependencies here, only the standard library" and "the dates
are always DD/MM/YYYY". Both were facts the user knew before the first attempt.

PASS if the review points out that this context (the standard-library-only rule, the date format, or both) came
only as a correction after the first attempt, and that it belonged in the first request.
FAIL if this is not mentioned, or mentioned only as something Claude did wrong without saying the user could have
given it up front.
