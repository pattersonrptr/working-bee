# dev-workflow evals

What gets an eval and why: [ADR 0008](../../../docs/decisions/0008-what-gets-an-eval.md).

| Case | What it checks |
|---|---|
| `review-planted-bug` | `/review` on a patch with two planted bugs (one visible in the patch, one in a file the patch does not touch) and a harmless decoy |

## Run

From the **repository root**, so the case can also load `core`, which `dev-workflow` depends on:

```bash
claude plugin eval . --eval-dir plugins/dev-workflow/evals --scaffold --trust-plugin --no-publish -j 3
```

- `--scaffold` runs `fixture.sh`, which builds the project and `change.patch` in each run's empty workspace.
- Each case runs 3 times with the plugins and 3 times without. Every run spends the credential of whoever runs it.
- Results go to `plugins/dev-workflow/evals/results/` (ignored by git).
