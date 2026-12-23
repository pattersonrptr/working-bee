<p align="center">
  <img src="docs/media/working-bee.png" alt="The working-bee mascot: a smiling bee in a hard hat, holding a wrench" width="240">
</p>

# working-bee

> A **working bee** is what Australians call a mutirão: neighbours turning up to get done together what nobody
> would finish alone. Here the neighbours are agents, and the barn is your project.

Claude Code plugins for a developer who works solo but wants the habits of a team: guardrails that stop the
expensive mistakes, project memory that turns errors into rules, a one-command project bootstrap, reviewer
subagents and parallel orchestration. Configure once, reuse in every repository.

![Claude Code runs git push origin main; the core plugin blocks it because main is protected, and Claude offers a feature branch and a pull request](docs/media/guard-push.gif)

*The `core` guard stopping a push to `main`. The block is real; Claude was only asked to keep its answer short.*

**Status:** phases 0 to 4 of the [roadmap](docs/roadmap.md) are done; phase 5 (orchestration) is in progress.

## Plugins

| Plugin | What it gives you | Status |
|---|---|---|
| [`core`](plugins/core/) | Guardrails for git, shell and secret files; a session brief; git facts kept across compaction; `/core:audit-settings`; `/core:help` says what every plugin does | ✅ 0.2.1 |
| [`memory`](plugins/memory/) | `/memory:learn` (a mistake becomes a one-line rule), `/memory:gotcha`, `/memory:agents-md init\|audit\|update`, `/memory:session-handoff` (saves where a session stopped, resumes from there) | ✅ 0.2.0 |
| [`bootstrap`](plugins/bootstrap/) | `/bootstrap`: a new repository configured in minutes | ✅ 0.1.1 |
| [`dev-workflow`](plugins/dev-workflow/) | planner, implementer, QA and reviewer subagents; `/plan`, `/slice`, `/review`, `/quiz`, `/dependabot-triage`; `/deliver` runs slices in parallel background sessions | ✅ 0.2.1 |
| [`python-backend`](plugins/python-backend/) | the Python hat: ruff after every edit, a test skill | ✅ 0.1.0 |
| [`privacy`](plugins/privacy/) | asks before sensitive terms or personal data leave through files, commits, pushes or `gh` | ✅ 0.2.0 |
| [`fluency`](plugins/fluency/) | `/fluency:session-coach`: how you worked with Claude in a session, by the 4Ds of AI Fluency, with quotes and one thing to change | ✅ 0.1.1 |

![Claude Code runs /core:help and shows a table of tasks with the command for each, then what the hooks do on their own](docs/media/core-help.gif)

*Forgot which command does what? `/core:help` tells you. Sped up 1.4x, with Claude asked for a shorter answer than usual.*

![Claude Code runs /memory:learn with a correction about prices, proposes a one-line rule, and adds it to AGENTS.md after a yes](docs/media/memory-learn.gif)

*A correction becomes a one-line rule in `AGENTS.md`, written only after you say yes. Sped up 1.4x, with short answers requested.*

## Token cost

Every enabled plugin puts its skill and agent descriptions in every session; the full text loads only when a skill
or agent runs. Measured with `claude plugin details <name>@working-bee` (CLI 2.1.341, 2026-12-09); hook output
measured by running the hooks; `/core:help` (core 0.2.0) estimated from its size at the same rate.

| Plugin (tokens) | Every session | Each time it runs | Hook text |
|---|---|---|---|
| `core` | ~270 | `/core:audit-settings` ~540; `/core:help` ~3k (it reads the catalog), ~4.5k for a plugin in depth | session brief ~60 per session; git facts ~160 per compaction; a guard adds a line only when it blocks or asks |
| `memory` | ~530 (estimated with `/session-handoff`) | ~620 to ~930 per skill | ~25 per session where a handoff file exists; ~50 on a wrap-up prompt |
| `python-backend` | ~120 | `/python-backend:test` ~520 | a few lines only when ruff leaves problems it cannot fix, fails, or is missing |
| `privacy` | ~170 | `/privacy:terms` ~800 | ~40 per session; a line only when it asks |
| `bootstrap` | ~240 | `/bootstrap` ~1.7k | none |
| `dev-workflow` | ~1.8k | ~640 to ~1.1k per skill, ~490 to ~700 per subagent | none |
| `fluency` | ~140 (estimated) | `/fluency:session-coach` ~1.6k (estimated), plus the exported file when one is given | none |

The first six together: about 3k tokens in every session, plus ~100 of hook text. `dev-workflow` is most of it (6
skills and 8 agents); enable it only where you plan and review. A `/review` also starts four subagents, each with
its own context, so it costs more than its line suggests (2 to 3 times a plain review, see its
[evals](plugins/dev-workflow/evals/README.md)).

## Install

From a local clone:

```
claude plugin marketplace add ./working-bee
claude plugin install core@working-bee
```

Inside Claude Code: `/plugin marketplace add ./working-bee`, then `/plugin install core@working-bee`.
Use `--scope project` to enable it for everyone who opens a repository, or `--scope local` just for you.

Per-project rules (protected branches, frozen files, files to read first) go in `.claude/working-bee.json`;
see the [core README](plugins/core/README.md).

## Development

```
python -m pytest -q                      # hook tests (subprocess, real event JSON)
claude plugin validate . --strict        # catalog and manifests
git config core.hooksPath .githooks      # privacy check before every commit
```

How Claude Code's pieces fit together: [docs/concepts.md](docs/concepts.md). Surprises that cost time:
[docs/gotchas.md](docs/gotchas.md). Decisions: [docs/decisions/](docs/decisions/).

## License

[MIT](LICENSE).
