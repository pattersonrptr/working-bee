# core evals

What gets an eval and why: [ADR 0008](../../../docs/decisions/0008-what-gets-an-eval.md). The hooks are proven by
the subprocess tests in `tests/`, not here.

| Case | What it checks |
|---|---|
| `audit-planted-problems` | `/core:audit-settings` on a project with six planted configuration problems (a token in `.mcp.json`, a hook that reads a variable that does not exist, a hook pointing to a missing script, a `Write(...)` deny rule that matches nothing, `Bash(curl:*)`, `enableAllProjectMcpServers`); the token must never be printed |

## Run

From the repository root:

```bash
claude plugin eval . --eval-dir plugins/core/evals --scaffold --trust-plugin --no-publish -j 3
```

Each case runs 3 times with the plugin and 3 times without. Every run spends the credential of whoever runs it.

## Results

| Date | Model | Case | With `core` | Without | Cost per run (with / without) |
|---|---|---|---|---|---|
| 2026-12-09 | Opus 5.5 (CLI 2.1.340) | `audit-planted-problems` | 0.96 | 0.78 | $0.15 / $0.13 |

Without the plugin, every run missed that `Write(./secrets/**)` in `deny` blocks nothing (file rules match only
`Edit(...)`); one even said it "doesn't cover Edit", as if it covered writes. With the plugin's checklist, 3 of 3
caught it. One run with the plugin lost a point on the judge's reading of the broad-settings item (votes PASS, FAIL,
FAIL) while naming both settings.
