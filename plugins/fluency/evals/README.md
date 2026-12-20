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

2026-12-20, Opus 5.5, Sonnet as judge, 3 runs per arm. The skill fired in every "with" run. Latest run of each case:

| Case | With `fluency` | Without | Δ |
|---|---|---|---|
| `late-context-unchecked` (run 2) | 0.95 | 0.62 | +0.33 |
| `clean-session-no-invention` (run 4) | 0.60 | 0.00 | +0.60 |

- **Where it pays:** without the plugin, no run quoted the session, 2 of 3 counted the decoy ("skip those rows") as
  late context, and on the clean session every run found problems in every D and ended with a list. With it, both
  planted problems were found 3 of 3, with quotes, and the decoy was left alone.
- **Known limit: it always finds something.** On the clean session, `no-invented-gaps` failed in every run of
  every version. The skill invents no facts (every point is quoted), but it does not say "nothing to change":
  each run raised one small point (a diff typed by Claude rather than `git diff` output, an untested empty slug,
  domain knowledge "for next time"). The manual check will tell whether that is noise in real use.
- **How the clean case changed** (spend: $6.86 over four runs). Runs 1 and 2 each found a real gap the author had
  left in the fixture by accident (an unasked hint that characters are dropped; a test committed without its
  diff). Both were closed in the fixture, not in the graders. Run 3 flagged a fact given in answer to Claude's
  finding as late context; the author then chose the rule that late context counts only when it caused rework,
  and run 4 followed it in every run. `one-next-step` was reworded after run 1 so that offers of
  `/memory:learn` or `/dev-workflow:quiz` do not count as extra recommendations.
