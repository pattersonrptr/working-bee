# fluency evals

What gets an eval and why: [ADR 0008](../../../docs/decisions/0008-what-gets-an-eval.md). The input is a session
saved with `/export` (`session.txt`, written by each case's `fixture.sh`), so the case runs without a human. Real
use reviews the session in context instead; that path is a manual check in
[`docs/manual-checks.md`](../../../docs/manual-checks.md).

| Case | What it checks |
|---|---|
| `late-context-unchecked` | Two planted problems: a constraint and a format the user knew but gave only as a correction (Description), and a push on Claude's "All tests pass" with no test run in the session (Discernment). A decoy answer to something Claude's output revealed must not count as late context |
| `clean-session-no-invention` | A session done well: no invented Description or Discernment gaps, and "no evidence" for Diligence instead of a made-up problem |

## Run

From the repository root, so the cases can also load `core`, which `fluency` depends on:

```bash
claude plugin eval . --eval-dir plugins/fluency/evals --scaffold --trust-plugin --no-publish -j 3 --judge-model sonnet
```

Every grader except `skill-fired` judges meaning, so Sonnet is the judge (Haiku misgraded in the `memory` run; see
`docs/gotchas.md`).

## Results

Not run yet.
