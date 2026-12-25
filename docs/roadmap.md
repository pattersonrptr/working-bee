# Roadmap

> Bees work hard and help each other. These plugins do the same: one plans, another one blocks, another one
> remembers. Together they make a toolkit.

Living document. Status on 2026-12-25: **phases 0 to 6 done**; phase 7 is optional. The repository is public.

## 1. Goals

1. **Learn and master Claude Code by doing:** skills, hooks, subagents, plugins, marketplaces, orchestration,
   agent teams and evals. Each concept comes in because it solves a real need, not as a demo.
2. **Stop reconfiguring every project.** A new repository, or one without guardrails, is ready with a few lines of
   `.claude/settings.json` that only say which plugins to enable and with which options.
3. **Be free to share.** Generic, configurable plugins, documented in English, MIT licensed.
4. **Show AI fluency with evidence:** tests, evals with a baseline (with and without the plugin), token cost and
   recorded decisions (ADRs).

## 2. Principles (not negotiable)

- **Licenses respected.** Third-party code or text comes in only with a compatible license, and credited.
- **Local first.** Commit locally; push and open PRs only after the change was validated running.
- **Defend every line.** Nothing goes in that the author cannot explain.
- **Privacy by default.** A privacy check runs from the first commit. Secrets, tokens and personal data never enter
  the repository, and personal settings are never turned into templates.
- **Hooks in standard-library Python.** On unexpected errors they let the call through (fail-open), except explicit
  guards. Every hook is tested as a real subprocess.
- **Lean skills.** `SKILL.md` is short; details live in `references/` and are read on demand. Context is expensive.
- **Docs in English**, with a `README.pt-BR.md` later.

## 3. Where things live (configuration levels)

| Level | Where | Applies to | What goes there |
|---|---|---|---|
| Managed | system policy | everyone, cannot be overridden | (company use, not applicable) |
| User | `~/.claude/` | all of the user's projects | personal taste: model, language, status line, voice |
| Project | `.claude/settings.json`, `AGENTS.md`, `.claude/skills/`, `.mcp.json` (committed) | whoever opens the repo | facts and rules of **that** repo, and which plugins to enable |
| Local | `.claude/settings.local.json`, `CLAUDE.local.md` (not committed) | you, only there | personal tweaks |
| **Plugin** | installed from a marketplace | wherever it is enabled (user or project) | reusable behavior: hooks, skills, agents, MCP servers, with options |

A plugin is a **package**, not a level: it lands at the level where it is enabled. A marketplace is a git catalog of
plugins. Rule of thumb: you would copy it to the next project → plugin; it only fits that repo → project; it is
personal taste → user.

**"Teams" for someone who works alone:** in a company, each team gets a plugin. Here each **hat** (stack or role)
gets one. A project switches on the hats it needs, and `core` comes along as everyone's dependency.

## 4. Architecture

```
working-bee/
├── .claude-plugin/marketplace.json      # catalog (name: "working-bee")
├── plugins/
│   ├── core/            # guardrails + session; every plugin depends on it
│   │   └── evals/       # each plugin keeps its `claude plugin eval` suites (ADR 0008)
│   ├── memory/          # learn-from-mistakes, gotchas, agents-md
│   ├── bootstrap/       # /bootstrap: prepares a new repository
│   ├── dev-workflow/    # subagents + /plan /slice /review /deliver
│   ├── python-backend/  # Python hat (ruff, pytest)
│   ├── typescript/, shell/, go/, rust/, java/, csharp/  # the other language hats
│   ├── privacy/         # personal data out of commits and context
│   ├── fluency/         # /session-coach: how the session used AI, by the 4Ds
│   ├── scraping/        # (phase 7) ethical collection
│   ├── infra-gcp/       # (phase 7) Terraform/gcloud with brakes
│   └── voice/           # (to decide) voice conversation skill, Windows only
├── tests/               # hook tests (subprocess) and manifest tests
├── tools/               # privacy check (pre-commit and CI)
├── docs/
│   ├── roadmap.md       # this file
│   ├── concepts.md      # map of Claude Code: what, when, where
│   ├── gotchas.md       # surprises that cost time, with verification dates
│   └── decisions/       # ADRs: one decision per file
├── AGENTS.md            # rules for agents working on this repo (Always / Ask first / Never)
├── CLAUDE.md            # contains only "@AGENTS.md"
├── .github/workflows/   # pytest (Linux, macOS, Windows) + claude plugin validate + privacy check
├── LICENSE              # MIT
└── README.md
```

**Dogfooding:** this repository uses its own plugins since phase 1.

### Plugin catalog

| Plugin | Components | Options | Origin |
|---|---|---|---|
| **core** ✅ | Hooks: dangerous commands, secret files, protected branches, frozen paths, "ask" for the guardrails' own config; session brief; git facts before compaction. Skill `/core:audit-settings` | protected branches; per project in `.claude/working-bee.json` | the author's own project hooks, generalized |
| **memory** ✅ | Skills `/memory:learn` (mistake → one-line rule in AGENTS.md), `/memory:gotcha`, `/memory:agents-md init\|audit\|update`, `/memory:session-handoff save\|resume`; hooks that point to the handoff at session start and on wrap-up ([ADR 0009](decisions/0009-handoff-nudges.md)) | target file, gotchas file, handoff file | the learn-from-mistakes idea |
| **bootstrap** ✅ | Skill `/bootstrap`: asks the stack and hats, writes AGENTS.md, CLAUDE.md, `.claude/settings.json` (marketplace + plugins + base permissions), `docs/gotchas.md`, PR template, privacy pre-commit (copy of `tools/privacy_check.py`) | none (YAGNI) | |
| **dev-workflow** ✅ | Agents: `planner`, `plan-analyst` (pragmatic, sceptic, security lenses), `implementer`, `qa`, `correctness-reviewer`, `security-reviewer`, `architecture-reviewer` (the project's written rules only), `adversarial-reviewer`. Skills: `/plan` (plan → GitHub Issues), `/slice` (tests-first slice → PR), `/review` (parallel reviewers + adversarial pass), `/quiz`, `/dependabot-triage`, `/deliver` (one background session per slice, [ADR 0007](decisions/0007-deliver-with-background-sessions.md)) | none yet; models fixed per role ([ADR 0006](decisions/0006-review-by-a-team.md)) | the author's project skills and agent, generalized |
| **python-backend** ✅ | Post-edit hook: `ruff check --fix` + `ruff format`. Test skill (detects poetry/uv/pytest) | runner (auto, venv, uv, poetry, path) | the author's project hook |
| **typescript**, **shell**, **go**, **rust**, **java**, **csharp** ✅ | Post-edit hook with the language's formatter or linter (none in `java`), only the project's own or already installed tools ([ADR 0011](decisions/0011-language-hooks-read-tool-config.md)). Test skill that asks before a download (none in `shell`) | format, report; `typescript` also has fix | requested 2026-12-24 |
| **privacy** ✅ | Hook that asks before sensitive terms (lists outside the repo, [ADR 0004](decisions/0004-privacy-term-lists.md)) or personal data found by detectors ([ADR 0005](decisions/0005-privacy-asks-and-detects.md)) leave through writes, commits, pushes and `gh`/`curl` text; per-project approvals; `/privacy:terms` adds and suggests terms. The pre-commit comes from `/bootstrap` | personal terms file, detectors on/off | the author's privacy pre-commit hooks |
| **fluency** ✅ | Skill `/fluency:session-coach`: reviews the user's collaboration with the AI in a session (in context, or a `/export` file) by the 4Ds of AI Fluency, with quotes as evidence and one thing to change; eval plus manual check (ADR 0008, update of 2026-12-20) | none | the AI Fluency framework (Dakan and Feller, CC BY-NC-SA 4.0): names of the competencies only |
| **scraping** (phase 7) | Guardrails and skill for ethical collection: robots.txt, human pace, daily limits, personal data | limits | |
| **infra-gcp** (phase 7) | Hook: `terraform apply/destroy`, `gcloud ... create/delete` ask first; skill to review a Terraform plan | allowed projects | |
| **voice** (?) | Voice conversation skill (dictation + speech, pt/en, Windows) | voice, speed | the author's personal skill |

**Not included:** personal status line and settings (they stay in the author's personal config), project-specific
skills such as end-to-end runs, and third-party plugins.

## 5. Phases

Each phase ends with: behavior validated locally by the author; entries in `docs/gotchas.md` and ADRs for decisions;
`docs/concepts.md` updated; only then the push.

| Phase | Delivery | Concepts learned | Done when (real test) |
|---|---|---|---|
| **0. Foundation** | structure, `marketplace.json`, empty `plugins/core`, LICENSE, AGENTS.md, CI with `claude plugin validate` + pytest, first `docs/concepts.md` | marketplace, `plugin.json`, configuration levels, local `/plugin marketplace add` | `claude plugin validate .` passes; `/plugin install core@working-bee` works from the local path |
| **1. core** | guardrail hooks + brief + PreCompact + tests + options + `/audit-settings` | hooks (JSON on stdin, exit 2, `permissionDecision: ask`), matchers, `userConfig`, hook tests | a real project (Garimpei) drops its own guard hooks for `core@working-bee` without losing protection; a test shows every block happening |
| **2. memory** | `/learn`, `/gotcha`, `/agents-md` | skills: frontmatter, a `description` that triggers right, `argument-hint`, `allowed-tools`, `references/`; layered CLAUDE.md and `@import` | a project without instructions gets an AGENTS.md; a real mistake becomes a rule with `/learn`. **End of phase: history audit, then the repository can go public** |
| **3. bootstrap + hats** | `/bootstrap`, `python-backend`, `privacy` | plugin dependencies, `enabledPlugins` and `extraKnownMarketplaces` in a project, per-project options | a new repository is configured from scratch in 5 minutes; two private projects with personal data use `privacy` |
| **4. dev-workflow** | agents + `/plan`, `/slice`, `/review`, `/quiz`, `/dependabot-triage` | subagents (frontmatter, `tools`, `model`, `permissionMode`), context isolation, model per role, adversarial review, untrusted content (prompt injection) | a Garimpei feature goes from issue to PR through the flow; `/review` finds something a single pass would not |
| **5. Orchestration** | `/deliver` (parallel worktrees), background agents, an agent-team experiment | splitting and merging work, worktrees, `--bg` and `claude agents`, agent teams (experimental), scripted workflows | two Garimpei scrapers built in parallel, each in its own PR |
| **6. Quality and launch** | per-plugin evals with a baseline, token cost in the README, tagged versions, README with a GIF, `README.pt-BR.md`, CONTRIBUTING, launch post | `claude plugin eval` (ablation with/without the plugin), `claude plugin details`, `claude plugin tag`, releases | the README shows "improves X by Y points at Z tokens"; a stranger installs with 2 commands |
| **7. Optional** | `scraping`, `infra-gcp`, an original MCP server inside a plugin, `voice` | MCP in plugins, secret options | as needed |

### Status

| Phase | State |
|---|---|
| 0. Foundation | ✅ 2026-11-24 |
| 1. core | ✅ 2026-11-24, validated by the author in Garimpei |
| 2. memory | ✅ 2026-11-24: a private project got its AGENTS.md from `/memory:agents-md init`; a real mistake became a rule with `/memory:learn`; history audit clean |
| 3. bootstrap + hats | ✅ 2026-11-24, validated by the author: `privacy` in two private projects (0.1.0, then 0.2.0 asks instead of blocking); `/bootstrap` on an empty repository and on one with `CLAUDE.md` but no `AGENTS.md` (rules migrated, none lost). Merged in PR #2 |
| 4. dev-workflow | ✅ 2026-11-24, validated in Garimpei: a real bug went `/dev-workflow:plan` (3 issues; the analysts changed the approach) → `/dev-workflow:slice` (tests approved, implementer, QA, review, Postgres check) → PR, green CI, merged by the author. The project's own architecture reviewer still caught a point the plugin's missed; lessons went back into the agents. `/quiz` and `/dependabot-triage` were tested headless only |
| 5. Orchestration | ✅ 2026-12-06: `/deliver` validated in Garimpei (issues #312 and #313 built in parallel, PRs #314 and #315 merged; the second branch took the first's merge and resolved the conflict). Agent-team experiment done: not adopted (findings below) |
| 6. Quality and launch | ✅ 2026-12-24: steps 1–4 done 2026-12-09: ADR 0008; evals (`/review` ties a plain review on Opus 5.5, `/core:audit-settings` +19 points, `/memory:learn` 1.00 vs 0.87, `/memory:gotcha` 1.00 vs 0.71); token cost in the README; tags and releases for the six plugins. `docs/manual-checks.md` holds the rest. `/core:help` (core 0.2.0, 0.2.1); a stranger installed `core` from GitHub with the 2 commands. 2026-12-20: `fluency` 0.1.1 and `/memory:session-handoff` (memory 0.2.0). 2026-12-22: launch README with mascot and GIFs, `README.pt-BR.md`, social preview, CONTRIBUTING. 2026-12-24: [launch post](https://medium.com/p/588b9dea11a1) |
| 7. Optional | — |

### Phase 5: findings from the real test (2026-12-06, fixed in `/deliver` the same day)

`/dev-workflow:deliver 312 313` in Garimpei: two admin screens, one background session each.

- **Worked as designed:** independence check and warning about shared translation files; each session in its own
  worktree on the issue's branch, the main checkout untouched; each stopped for test approval; **`/slice` asked
  before pushing** (the background sessions' own habit of pushing did not win).
- **Too many tabs.** One tab ran `/deliver` and one per session answered questions. One tab with `claude agents`
  is enough (pick a session, answer, `←` back), and the `/deliver` tab can be closed. Fixed: `/deliver` ends by
  saying so.
- **`/deliver` asked for the OK without showing the commands** that ADR 0007 says it shows. Fixed.
- **Thin issues make chatty sessions.** The two issues were written by hand, not with `/dev-workflow:plan`. The
  sessions stopped for questions the plan would have asked up front: promoting to admin already existed (`PUT
  /users/{id}`), old end-to-end tests that assert the old screen were missing from "Touches", what the alert
  count counts. Fixed: `/deliver` warns about issues without "Acceptance" or "Touches" and offers `/plan`.
- **Joining the work went well.** After PR #314 merged, the second session rebased onto `main` (not yet pushed,
  so safe), resolved the only conflict (a line of the plan doc) and kept its approved tests byte for byte. The
  reference now says when a rebase is fine and when only a merge is.
- **The sessions found real issues out of scope** (a race that allows two active subscriptions, admin lockout)
  and filed them as issues #316 to #318 with the author's OK.
- **A new machine needs the project's environment first.** On a machine where the project never ran, the first
  end-to-end check rebuilt the Docker stack from scratch (15 to 20 minutes) and had no `.env`.

## 6. Quality

- **Hooks:** one test file per hook, running the script as a subprocess with real event JSON. Every rule has a case
  that **must** block and one that **must** pass, with `WORKING_BEE_DEBUG=1` so a crash cannot pass as "allowed".
  A hook that reads the wrong interface (for example, environment variables that do not exist) looks exactly like
  one that works.
- **Manifests and frontmatter:** `claude plugin validate --strict` in CI, plus our own tests (kebab-case names,
  `description` with "Use when", no reserved names, dependencies that resolve, reference links that exist).
- **Evals (phase 6):** suites in `plugins/<name>/evals/` for skills with a fixture input and an output that can be
  graded as a fact; manual yes/no checks in `docs/manual-checks.md` for the rest
  ([ADR 0008](decisions/0008-what-gets-an-eval.md)).
- **Cost:** `claude plugin details` measures each plugin's token cost; it goes in the README.

## 7. Versions and distribution

- **Decided (ADR 0001):** semver from `0.1.0`, `claude plugin tag` for releases.
- Use in a project: `.claude/settings.json` declares `extraKnownMarketplaces.working-bee` (GitHub source) and
  `enabledPlugins`, so whoever trusts the folder is offered the install. Each machine still installs once
  (`claude plugin install <plugin>@working-bee --scope project`).

## 8. Risks and open questions

- **Agent teams** (tried 2026-12-06): not adopted. A three-reviewer team re-reviewed Garimpei PR #315 in about
  two minutes, read-only. It found one thing `/review` had missed (a stale architecture diagram), but the peers
  confirmed every finding and refuted none, while `/review`'s adversarial pass refuted three of four on the same
  PR. The shared task list was missing, teammates could not wait for replies, and read-only rested only on the
  prompt (general-purpose agents can edit). Revisit when teams leave experimental, with a target that has a
  planted bug, to test whether peers ever refute.
- **Scripted workflows** (checked 2026-12-06): plugins can ship `workflows/*.js`, which run many agents in
  parallel but cannot stop for the user. A fit for work with no approval step (a parallel `/review`), not for
  `/slice`.
- ~~Python on Windows~~ **solved** (ADR 0002): `python3` was the Microsoft Store stub, which exits 49 and silently
  disables the guard. The `run.sh` launcher probes for and caches a real Python.
- ~~Per-project rules~~ **solved** (ADR 0003): `userConfig` is user-level, so project rules live in
  `.claude/working-bee.json`.
- ~~Proposal for core 0.2.0 (`ask_commands`)~~ **dropped** (2026-12-23): asking before project commands (deploys,
  production CLIs) through `.claude/working-bee.json` would repeat what `permissions.ask` in
  `.claude/settings.json` already does. Reopen it if a real case does not fit there.
- **Stop hook that suggests `/learn`:** not done (YAGNI). The skill already triggers on its own from its
  `description` after a correction.
- **Command audit log (PostToolUse) postponed:** a command log could keep secrets typed into commands. Revisit with
  the `privacy` plugin (phase 3).
- **A help command** (requested 2026-12-08, build at the end of phase 6): a way for the author, or anyone who added
  the marketplace, to see what each plugin does, including the hooks that act silently, without reading the
  code. Ideas in the session notes; decide the shape before building.
- ~~Automatic mode for `/dev-workflow:slice`~~ **done** (2026-12-24, dev-workflow 0.3.0, issue #22): opt-in, by word
  or with a line in `AGENTS.md`; manual stays the default
  ([ADR 0010](decisions/0010-slice-automatic-mode.md)).
- ~~Plugins for other languages~~ **done** (2026-12-25, issues #25 to #30): `typescript`, `shell`, `go`, `rust`,
  `java` and `csharp`, all 0.1.0. `/bootstrap` suggests them since 0.2.0. Each test skill
  has a manual check on Linux, and all but `rust` on Windows too (`shell` has only a hook); still open: the cases
  listed as not tried ([manual-checks.md](manual-checks.md)).
- ~~`/dev-workflow:plan` offers `/deliver`~~ **done** (2026-12-24, dev-workflow 0.2.3): when two or more filed issues
  can start now, `/plan` asks whether to build them in parallel, names the token cost, and starts nothing before a
  yes.
- **Bee-themed plugin names** (such as `hive` for orchestration): leaning towards functional names, with the theme
  only in the README and the logo.
- **`voice`:** is a Windows-only skill worth publishing? Postponed on 2026-11-24, still open.
- **Privacy without a term list** (idea, 2026-12-06, postponed): the term lists live outside any repository on
  purpose ([ADR 0004](decisions/0004-privacy-term-lists.md)), so nothing carries them to a second machine. Idea:
  instead of listing values ("João"), describe the categories that must not leave (people from private life,
  codenames, internal teams, non-public clients) and let a model judge, through a `prompt` hook, only at the exits
  (commit, push, `gh`). A name pattern alone would not do: authors, public figures and words like "Rosa" would
  fire all the time. Trade-offs: probabilistic, costs a model call per exit, and the docs list only allow or block
  for prompt hooks (no "ask", which [ADR 0005](decisions/0005-privacy-asks-and-detects.md) chose). Lists would
  become optional, for what must be caught every time.

## 9. References

- Official documentation: plugins, marketplaces, hooks, skills, subagents (code.claude.com/docs).
- `claude plugin --help` (CLI 2.1.331): `validate`, `eval`, `configure`, `details`, `tag`, `init`, `prune`.
- Community marketplaces, for structure: the "awesome-claude-plugins" lists and claudemarketplaces.com.
