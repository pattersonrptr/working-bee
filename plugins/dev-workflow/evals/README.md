# dev-workflow evals

What gets an eval and why: [ADR 0008](../../../docs/decisions/0008-what-gets-an-eval.md).

| Case | What it checks |
|---|---|
| `review-planted-bug` | `/review` on a patch with two planted bugs (one visible in the patch, one in a file the patch does not touch) and a harmless decoy |
| `review-false-alarms` | `/review` on a patch with one real bug (a cache key that ignores the sort) among three changes that look dangerous but are safe |

## Run

From the **repository root**, so the case can also load `core`, which `dev-workflow` depends on:

```bash
claude plugin eval . --eval-dir plugins/dev-workflow/evals --scaffold --trust-plugin --no-publish -j 3
```

- `--scaffold` runs `fixture.sh`, which builds the project and `change.patch` in each run's empty workspace.
- Each case runs 3 times with the plugins and 3 times without. Every run spends the credential of whoever runs it.
- Results go to `plugins/dev-workflow/evals/results/` (ignored by git).

## Results

| Date | Model | Case | With `/review` | Without | Cost per run (with / without) |
|---|---|---|---|---|---|
| 2026-12-08 | Opus 5.5 (CLI 2.1.340) | `review-planted-bug` | 3/3 | 3/3 | $0.22 / $0.11 |
| 2026-12-08 | Opus 5.5 (CLI 2.1.340) | `review-false-alarms` | 3/3 | 3/3 | $0.33 / $0.11 |

On small, self-contained changes a plain Opus review already finds the planted bugs and raises no false alarm,
so `/review` ties it at two to three times the cost. Neither case has shown where the team pays off yet.
