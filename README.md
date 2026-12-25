<p align="center">
  <img src="docs/media/working-bee.png" alt="The working-bee mascot: a smiling bee in a hard hat, holding a wrench" width="240">
</p>

# working-bee

**English** · [Português](README.pt-BR.md)

> Bees work hard and help each other. These plugins do the same: one plans, another one blocks, another one
> remembers. Together they make a toolkit.

Claude Code plugins for a developer who works solo but wants the habits of a team: guardrails that stop the
expensive mistakes, project memory that turns errors into rules, a one-command project bootstrap, reviewer
subagents and parallel orchestration. Configure once, reuse in every repository. Works for real teams too: the
setup can travel with the repository.

![Claude Code runs git push origin main; the core plugin blocks it because main is protected, and Claude offers a feature branch and a pull request](docs/media/guard-push.gif)

*The `core` guard stopping a push to `main`. The block is real; Claude was only asked to keep its answer short.*

## Install

Inside Claude Code:

```
/plugin marketplace add pattersonrptr/working-bee
/plugin install core@working-bee
```

Start with `core`: the guards work from the next session, with nothing to configure. Add the others the same way
when you need them, and run `/core:help` to see what you have. The hooks need Python 3.10 or newer.

From a shell, use `claude plugin install core@working-bee`, with `--scope project` to enable it for everyone who
opens the repository or `--scope local` for just you there. Per-project rules (protected branches, frozen files,
files to read first) go in `.claude/working-bee.json`; see the [core README](plugins/core/README.md).

**Status:** version 0.x, used by the author in real projects. Phases 0 to 6 of the [roadmap](docs/roadmap.md) are done;
phase 7 is optional.

## Plugins

| Plugin | What it gives you | Status |
|---|---|---|
| [`core`](plugins/core/) | Guardrails for git, shell and secret files; a session brief; git facts kept across compaction; `/core:audit-settings`; `/core:help` says what every plugin does | ✅ 0.2.3 |
| [`memory`](plugins/memory/) | `/memory:learn` (a mistake becomes a one-line rule), `/memory:gotcha`, `/memory:agents-md init\|audit\|update`, `/memory:session-handoff` (saves where a session stopped, resumes from there) | ✅ 0.2.0 |
| [`bootstrap`](plugins/bootstrap/) | `/bootstrap`: a new repository configured in minutes, with the plugins for its languages | ✅ 0.2.2 |
| [`dev-workflow`](plugins/dev-workflow/) | planner, implementer, QA and reviewer subagents; `/plan`, `/slice`, `/review`, `/quiz`, `/dependabot-triage`; `/deliver` runs slices in parallel background sessions | ✅ 0.3.0 |
| [`python-backend`](plugins/python-backend/) | the Python hat: ruff after every edit, a test skill | ✅ 0.1.4 |
| [`shell`](plugins/shell/) | the shell hat: shellcheck after every edit, shfmt where the project declares it | ✅ 0.1.0 |
| [`typescript`](plugins/typescript/) | the TypeScript and JavaScript hat: the project's own ESLint, Prettier or Biome after every edit, a test skill | ✅ 0.1.0 |
| [`go`](plugins/go/) | the Go hat: gofmt after every edit, a test skill that never downloads modules without asking | ✅ 0.1.0 |
| [`rust`](plugins/rust/) | the Rust hat: rustfmt after every edit, a test skill that never downloads crates without asking | ✅ 0.1.0 |
| [`java`](plugins/java/) | the Java hat: a test skill for Maven and Gradle that works offline and asks before downloading | ✅ 0.1.0 |
| [`csharp`](plugins/csharp/) | the C# hat: CSharpier after every edit where the project declares it, a test skill that never restores packages without asking | ✅ 0.1.0 |
| [`privacy`](plugins/privacy/) | asks before sensitive terms, personal data or access keys leave through files, commits, pushes or `gh` | ✅ 0.3.2 |
| [`fluency`](plugins/fluency/) | `/fluency:session-coach`: how you worked with Claude in a session, by the 4Ds of AI Fluency, with quotes and one thing to change | ✅ 0.1.1 |

![Claude Code runs /core:help and shows a table of tasks with the command for each, then what the hooks do on their own](docs/media/core-help.gif)

*Forgot which command does what? `/core:help` tells you. Sped up 1.4x, with Claude asked for a shorter answer than usual.*

![Claude Code runs /memory:learn with a correction about prices, proposes a one-line rule, and adds it to AGENTS.md after a yes](docs/media/memory-learn.gif)

*A correction becomes a one-line rule in `AGENTS.md`, written only after you say yes. Sped up 1.4x, with short answers requested.*

## Does it help?

Skills that can be graded are tested with and without the plugin, three runs each, on Opus 5.5. These are small
suites, one or two cases per skill, so read them as evidence, not proof. The score is the share of checks passed.

| Skill | With | Without | What made the difference |
|---|---|---|---|
| [`/core:audit-settings`](plugins/core/evals/README.md) | 0.96 | 0.78 | every run without it missed a deny rule that blocks nothing |
| [`/memory:learn`](plugins/memory/evals/README.md) | 1.00 | 0.87 | proposes a guard, not only a rule, after a costly mistake |
| [`/memory:gotcha`](plugins/memory/evals/README.md) | 1.00 | 0.71 | updates the existing entry instead of adding a second one |
| [`/fluency:session-coach`](plugins/fluency/evals/README.md), session with problems | 0.95 | 0.62 | quotes the session as evidence |
| [`/fluency:session-coach`](plugins/fluency/evals/README.md), clean session | 0.60 | 0.00 | does not find problems in every area, but still never says "nothing to change" |
| [`/dev-workflow:review`](plugins/dev-workflow/evals/README.md) | 1.00 | 1.00 | **none: a tie, at 2 to 3 times the cost** |

The tie is real: on small changes, a plain Opus review already finds the planted bugs, and no case has shown yet
where the review team pays off. The hooks are not in the table because they do not depend on the model: each rule
has a test that must block and one that must pass. What gets an eval, and why:
[ADR 0008](docs/decisions/0008-what-gets-an-eval.md).

## Token cost

Every enabled plugin puts its skill and agent descriptions in every session; the full text loads only when a skill
or agent runs. Measured with `claude plugin details` (CLI 2.1.358, 2026-12-25). Hook output was measured by running
the hooks (2026-12-09); the files a skill reads are estimated from their size.

| Plugin (tokens) | Every session | Each time it runs | Hook text |
|---|---|---|---|
| `core` | ~270 | `/core:audit-settings` ~500; `/core:help` ~4.6k (it reads the catalog), more for a plugin in depth | session brief ~60 per session; git facts ~160 per compaction; a guard adds a line only when it blocks or asks |
| `memory` | ~590 | ~610 to ~1.2k per skill | ~25 per session where a handoff file exists; ~50 on a wrap-up prompt |
| `python-backend` | ~120 | `/python-backend:test` ~520 | a few lines only when ruff leaves problems it cannot fix, fails, or is missing |
| `typescript` | ~150 | `/typescript:test` ~1.2k | up to 20 lines per tool only when errors are left; a note when a tool fails or is missing |
| `shell` | 0 | no skill | up to 20 lines only when shellcheck finds something; a note when a tool fails or is missing |
| `go` | ~120 | `/go:test` ~1.2k | up to 20 lines only on a syntax error; a note when gofmt fails or is missing |
| `rust` | ~140 | `/rust:test` ~1.4k | up to 20 lines only on a syntax error; a note when rustfmt fails or is missing |
| `java` | ~150 | `/java:test` ~2.2k | none |
| `csharp` | ~130 | `/csharp:test` ~1.1k | up to 20 lines only on a syntax error; a note when CSharpier cannot run |
| `privacy` | ~170 | `/privacy:terms` ~810 | ~40 per session; a line only when it asks |
| `bootstrap` | ~240 | `/bootstrap` ~1.7k | none |
| `dev-workflow` | ~1.8k | ~730 to ~1.2k per skill, ~490 to ~690 per subagent | none |
| `fluency` | ~220 | `/fluency:session-coach` ~1.9k with its reference, plus the exported file when one is given | none |

A project needs only the hats for its languages, and each one costs 150 tokens or less per session. All thirteen
together: about 4.1k tokens in every session, plus ~100 of hook text. `dev-workflow` is the largest part (6 skills
and 8 agents); enable it only where you plan and review. A `/review` also starts four subagents, each with
its own context, so it costs more than its line suggests (2 to 3 times a plain review, see its
[evals](plugins/dev-workflow/evals/README.md)).

## Development

```
claude plugin marketplace add .          # use this clone instead of GitHub
python -m pytest -q                      # hook tests (subprocess, real event JSON)
claude plugin validate . --strict        # catalog and manifests
git config core.hooksPath .githooks      # privacy check before every commit
```

Want to help? See [CONTRIBUTING.md](CONTRIBUTING.md).

How Claude Code's pieces fit together: [docs/concepts.md](docs/concepts.md). Surprises that cost time:
[docs/gotchas.md](docs/gotchas.md). Decisions: [docs/decisions/](docs/decisions/).

## License

[MIT](LICENSE).
