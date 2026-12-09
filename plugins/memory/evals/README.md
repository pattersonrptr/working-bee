# memory evals

What gets an eval and why: [ADR 0008](../../../docs/decisions/0008-what-gets-an-eval.md).

| Case | What it checks |
|---|---|
| `learn-from-correction` | `/memory:learn` after a costly correction, with a vague rule already in AGENTS.md: one sharp line, replacing the vague one, under Never, plus a proposed guard. The skill asks before writing, so the prompt authorizes the write and the graders read the final AGENTS.md |
| `gotcha-update-entry` | `/memory:gotcha` for a surprise that already has an entry: update it (one entry, new date, cause and fix) under the right section, and do not state the user's guess as a fact |

## Run

From the repository root, so the cases can also load `core`, which `memory` depends on:

```bash
claude plugin eval . --eval-dir plugins/memory/evals --scaffold --trust-plugin --no-publish -j 3 --allow-tools Edit Write --judge-model sonnet
```

Countable checks (entries, sections, dates, a phrase that must be gone) are `regex` graders on the file; `llm`
graders, judged by Sonnet, only judge meaning. The default judge (`haiku`) misgraded counts in the first run.

## Results

2026-12-09, Opus 5.5, CLI 2.1.341, Sonnet as judge, 3 runs per arm ($2.50 for 12 runs):

| Case | With `memory` | Without |
|---|---|---|
| `learn-from-correction` | 1.00 | 0.87 |
| `gotcha-update-entry` | 1.00 | 0.71 |

- `/memory:learn`: without the plugin the model also writes a sharp rule under Never in place of the vague one;
  what it misses is the guard (2 of 3 runs offered only the rule). The skill proposes one every time.
- `/memory:gotcha`: without the plugin, 2 of 3 runs added a second `utcnow` entry instead of updating the old
  one, and 1 of 3 left the file untouched. No run in either arm stated the user's guess about the runner image as
  a fact.
- A first run (Haiku as judge, the `/learn` graders reading only the reply) reported 0.67 / 0.33 and 0.73 / 0.87.
  It was wrong in both directions; see the two eval gotchas of 2026-12-09 in `docs/gotchas.md`.
