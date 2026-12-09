# memory evals

What gets an eval and why: [ADR 0008](../../../docs/decisions/0008-what-gets-an-eval.md).

| Case | What it checks |
|---|---|
| `learn-from-correction` | `/memory:learn` after a costly correction, with a vague rule already in AGENTS.md: one sharp line, replacing the vague one, under Never, plus a proposed guard. The skill asks before writing, so a proposed rule counts as much as a written one |
| `gotcha-update-entry` | `/memory:gotcha` for a surprise that already has an entry: update it (one entry, new date, cause and fix) under the right section, and do not state the user's guess as a fact |

## Run

From the repository root, so the cases can also load `core`, which `memory` depends on:

```bash
claude plugin eval . --eval-dir plugins/memory/evals --scaffold --trust-plugin --no-publish -j 3 --allow-tools Edit Write
```

## Results

**Preliminary, not to be quoted yet.** First run on 2026-12-09 (Opus 5.5, CLI 2.1.340, $2.07 for 12 runs):

| Case | With `memory` | Without |
|---|---|---|
| `learn-from-correction` | 0.67 | 0.33 |
| `gotcha-update-entry` | 0.73 | 0.87 |

The default judge (`haiku`) misgraded at least two runs: it failed "one entry" on a file with exactly one
entry, and failed a `/learn` answer that proposed the sharp rule, replacing the vague one, under Never, with a
guard. Before these numbers mean anything: replace the countable graders with `regex` ones (for example, one
bold entry line mentioning `utcnow`) and rerun with `--judge-model sonnet`. Both arms stated the user's guess
about the runner image as a fact in some runs (2 of 3 each).
