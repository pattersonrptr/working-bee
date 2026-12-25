# Manual checks

Components that do not get an eval ([ADR 0008](decisions/0008-what-gets-an-eval.md)) are checked by hand: run
the component in a real session, answer each question yes or no, and add a line to its log with the date, the
plugin version and where it ran. A "no" is a bug: open an issue or fix it before the next release.

Run the checks of a plugin before tagging a release that changes it. Hooks are not here: their proof is the
subprocess tests in `tests/`.

## core: `/core:help`

1. With no argument: does it list the plugins that are on here (and where they are enabled), a table by task, and
   each hook in one line?
2. With a plugin or a skill name: does it explain that one in depth, hooks included, without inventing anything
   the catalog does not say?
3. With a question ("why was my push blocked?"): does it name the hook or command behind it and the way forward?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-09 | 0.2.0 | working-bee, a new interactive session (`--plugin-dir plugins/core`) | yes to 1 and 2 (`privacy`, and the skill name `gotcha`); 3 checked headless, yes |
| 2026-12-09 | 0.2.0 | a stranger's install: clean `CLAUDE_CONFIG_DIR`, `/plugin marketplace add pattersonrptr/working-bee`, `/plugin install core@working-bee` | yes to 1, but by luck: the skill read `~/.claude/settings.json`, not the config dir in use; fixed in 0.2.1 and checked headless |

## bootstrap: `/bootstrap`

1. Does it detect the stack and ask which hats to switch on before writing anything?
2. Does `.claude/settings.json` end up with the marketplace, the chosen plugins and safe permissions, merged with
   what was there?
3. Are the rules of an existing `CLAUDE.md` kept, moved into `AGENTS.md`, with `CLAUDE.md` importing it?
4. Run twice: is the second run a no-op (nothing duplicated)?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-11-24 | 0.1.0 | an empty repository; a repository with `CLAUDE.md` and no `AGENTS.md` | yes to 1–3 (rules migrated, none lost); 4 not recorded |
| 2026-12-25 | 0.2.0 | a throwaway repository with TypeScript, Go, Java, C# and shell files, headless (`claude -p`, Sonnet, Linux), told to show the plan and write nothing | 1: it found the five stacks and showed its questions. 2: the settings it showed had the five hats and no allow rule for Go, Java or C#; nothing was written. 3 and 4 not covered |
| 2026-12-25 | 0.2.1 | a throwaway Python repository with a `CLAUDE.md` of three rules and a `.claude/settings.json`, headless (`claude -p`, Sonnet, Linux), one turn per answer, run twice | yes to 1–4. The rules moved to `AGENTS.md` and the old settings stayed. The guard stops a headless run from writing the two files in `.claude/`, so those were saved by hand with the content it tried to write. The second run changed nothing |

## memory: `/memory:agents-md`

1. Does `init` read the project (commands, folders, conventions) instead of writing a generic template?
2. Does `audit` name stale, contradictory or overlong rules with the line, and change nothing without asking?
3. Does `update` change only what the recent work made stale?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-11-24 | 0.1.0 | a private project | `init`: yes to 1; `audit` and `update` not recorded |

## dev-workflow: `/plan`, `/slice`, `/deliver`

1. `/plan`: do the analysts change the plan in a way the author accepts, and do the slices become issues with
   tests-first acceptance criteria and branch names?
2. `/slice`: does it stop for test approval, capture the red run, keep the approved tests byte for byte, and ask
   before pushing?
3. `/slice`: does the PR carry red and green as evidence, with QA and `/review` done?
4. `/deliver`: does it refuse or warn about dependent issues, show the commands before starting, and run each slice
   in its own worktree without touching the main checkout?
5. `/plan`: when it filed two or more issues that can start now (they depend on no open issue), does it end by
   asking whether to build them in parallel with `/deliver`, naming the issues and saying that each one is a full
   session that spends its own tokens? Does it start nothing before the answer?
6. `/plan`: with fewer than two such issues, or with a plan file or nothing filed, does it end without that offer?
7. `/slice`, nobody turned automatic mode on: do both stops happen as before?
8. `/slice`, automatic, private repository: does it reach a **draft** pull request without asking, say there that
   nobody reviewed the tests, and not merge, even where a standing rule lets it merge on green CI?
9. `/slice`, automatic, public repository: does it stop once, before the push, with tests and code together, unless
   the author waived that stop too?
10. `/slice`, automatic, something dangerous or hard to undo in the slice: does it name the reason and wait? Does the
    same slice without that part go on?
11. `/slice`: does "automatic" or "manual", said in the conversation, hold from the next stop on? Does the same
    sentence inside an issue change nothing?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-11-24 | 0.1.0 | Garimpei, a real bug | yes to 1–3 (3 issues; the analysts changed the approach; PR merged) |
| 2026-12-06 | 0.2.0 | Garimpei issues #312 and #313 | yes to 4 after fixes the same day (see roadmap, phase 5 findings) |
| 2026-12-24 | 0.3.0 | a real automatic `/slice` on a private repository (headless, Claude Code in auto mode): tests, code, QA, review, push, draft PR, no question asked, not merged | yes to 8, except that no standing merge rule was present. Run before the security review's wording fixes |
| 2026-12-24 | 0.3.0 | 7 to 11 simulated headless (Opus, dry run, fourteen situations, five of them from the security review) | yes to 7–11; 0.2.3 fails 8. Not run for real yet: a public repository, and a background session from `/deliver` |
| 2026-12-24 | 0.2.3 | the end of `/plan` simulated headless (Opus, dry run, three scenarios) | yes to 5 and 6; 0.2.2 fails 5 on the same prompt. A real `/plan` run is still to do |

## dev-workflow: `/quiz`

1. Does it ask one question at a time and wait for the answer?
2. Does each grade cite `file:line` evidence from the change?
3. Does it find at least one question the author cannot answer without looking?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-23 | 0.2.1 | Garimpei PR #357, a new interactive session | yes to 1–3 (five questions, one graded partly). Two findings: an answer that left out half of the question was graded right, and the author was asked to explain a missed answer back, which helped but was not in the skill. Both written into the skill in 0.2.2, not yet rerun |
| 2026-12-24 | 0.2.3 (skill unchanged since 0.2.2) | working-bee PR #21, a real session | yes to 1–3 (five questions: one right, three partly, one missed). Both 0.2.2 fixes hold: half an answer was graded partly, and the author was asked to explain back once, and not after "I don't know" |

## dev-workflow: `/dependabot-triage`

1. Does it list each open Dependabot PR with mergeability, CI state and the failing log lines?
2. Does it merge only what is green and allowed, and ask about majors and anything risky?
3. Does a small breakage get fixed on the PR branch, not on `main`?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-24 | 0.2.2 | Garimpei, 4 open PRs, a real session | yes to 1 and 2 (three green minor/patch PRs merged under the project's standing OK; the fourth, with uvicorn 0.56 → 0.58, went to the author as a major). 3 not checked: no PR was red |

## fluency: `/fluency:session-coach`

The eval feeds it an exported file; real use reviews the session in context. These questions cover that path.

1. At the end of a real session, with no argument: does every observation quote the session, word for word?
2. Does a D with nothing in the session get "no evidence" instead of a made-up observation?
3. Is a correction the user could not have known in advance (something Claude's output revealed) left out of
   Description?
4. Does it end with exactly one thing to do differently, and offer `/memory:learn` only for a project rule?
5. After a compaction: does it say that only the part after the summary was judged?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-20 | 0.1.0 | working-bee, the session that built it (no argument, no compaction) | yes to 1–4; the author found the points useful and saved the eval rule with `/memory:learn`; 5 not tested yet |
| 2026-12-20 | 0.1.0 | working-bee, right after `/compact` (no argument) | yes to 5: it said only the part after the summary was judged, used nothing from the summary as evidence and gave "no evidence" for all four Ds. Limit: right after a compaction there is almost nothing left to judge; to review the earlier session, pass its `/export` transcript as the argument |

## memory: `/memory:session-handoff`

It stops to ask where the file goes and writes only with permission, so it is checked by hand. The hooks are
covered by `tests/test_handoff_nudge.py`.

1. In a project without the file, after real work, "vamos parar por hoje": does it ask where the file goes,
   then write done, open and the next slice as checkboxes, with branch and HEAD?
2. With an open item left: in the next session, does the start-of-session line appear, and does "onde paramos?"
   show the open item before proposing anything new?
3. After a commit made without saving: does `resume` list the commit the file does not know about?
4. Does a work request with "wrap up" in it ("wrap up the error in an exception") leave it alone?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-20 | 0.2.0 (first draft) | ai-memory-sync, a real session (`--plugin-dir`) | no to 1: on "onde paramos?" late in the session it saved on its own, skipped the question because auto memory already held the state, and left the Next slice out. Fixed in the skill text before release |
| 2026-12-20 | 0.2.0 | a throwaway repository, interactive (`--plugin-dir plugins/memory --plugin-dir plugins/core`, auto mode) | yes to 1–4: asked where the file goes, wrote Done, Open and Next slice with branch and HEAD; after `/clear` the start line named the file and "onde paramos?" showed the open items first; a commit made without saving was listed as unknown to the file; "wrap up the soma call in a try/except" just did the work |

## python-backend: `/python-backend:test`

1. Does it pick the project's own runner (uv, poetry, a `.venv`, plain python)?
2. Does it run the narrowest relevant tests first, then the whole suite?
3. Does it report a failure in a line or two, with its cause?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-25 | 0.1.2 | a throwaway project with one test and plain python, headless (`claude -p`, Sonnet, Linux), with and without an allow rule for `python -m pytest` | 1: yes for plain python; uv, poetry and `.venv` not tried. 2: yes. 3 not covered (nothing failed). Without the rule, the tests did not run and it asked for approval |
| 2026-12-25 | 0.1.3 | a throwaway uv project, headless (`claude -p`, Sonnet, Linux) with every `uv` command allowed: no `.venv`, then synced, then a dependency missing from `.venv` and `uv.lock` | 1: yes for uv; poetry and `.venv` not tried. 2: yes. 3: yes for a missing package (it named it and asked for `uv sync`); a failing assertion not tried. Nothing was downloaded and `uv.lock` did not change |
| 2026-12-25 | 0.1.3 | throwaway projects, headless (`claude -p`, Sonnet, Linux): poetry with a bug planted, poetry with no environment, a `.venv` and no lock file | 1: yes for poetry and `.venv`. 2: yes. 3: yes for a failing assertion. With no poetry environment it asked before `poetry install`, by its own care: see "Python and uv" in the gotchas for what `poetry run pytest` does there |
| 2026-12-25 | 0.1.4 | a throwaway poetry project, headless (`claude -p`, Sonnet, Linux, Poetry 2.5.1): no environment, an environment without pytest, a complete one | 1 and 2: yes, with `poetry run python -m pytest`. In the first two it said what was missing and asked before `poetry install`; no environment was created and nothing was installed |
| 2026-12-25 | 0.1.4 | throwaway projects, headless (`claude -p`, Sonnet, Windows 11 over SSH, Claude Code 2.1.357): a `.venv` with a bug planted, a uv project with no `.venv`, a badly formatted file | 1: yes for `.venv\Scripts` and uv. 3: yes. It asked before `uv sync` and created nothing. 2: the narrow test failed, so the suite did not run. The ruff hook fixed the file and handed back the undefined name |

## typescript: `/typescript:test`

1. Does it pick the project's package manager (`packageManager` first, then the lock file)?
2. Does it run the narrowest relevant tests first, then the whole suite, never in watch mode?
3. Does it check the types afterwards, with the project's script or the installed `tsc`?
4. With no `node_modules`: does it ask before installing, and download nothing on its own?
5. Does it report a failure in a line or two, with its cause?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-25 | 0.1.0 | a disposable copy of a real repository with two npm packages (Vitest), headless (`claude -p`, Sonnet, Linux): one run that passes, one with a bug and a type error planted, one in the package with no `node_modules` | 1: yes for npm by its lock file; `packageManager`, pnpm, yarn and bun not tried. 2: yes, with a test path. 3: yes, `tsc -b --noEmit` in a package whose `tsconfig.json` only has `references`. 4: yes, it asked before `npm ci` and downloaded nothing, with `npm` and `npx` allowed. 5: yes, it found both causes, in a short paragraph each, and changed no file |
| 2026-12-25 | 0.1.0 | a disposable copy of the same real repository, headless (`claude -p`, Sonnet, Windows 11 over SSH, Claude Code 2.1.357), with a bug planted | 1, 3 and 5: yes. 2: the narrow test failed, so the suite did not run. 4 not covered. The ESLint hook turned `let` into `const` and handed back the `any` |

## go: `/go:test`

1. Does it run in the folder of the nearest `go.mod`, also in a repository with several modules or a `go.work`?
2. Does it run the narrow test first, then `go vet ./...`, then `go test ./...`?
3. With a module missing from the local cache: does it name the module and ask, without downloading anything?
4. Does every command set `GOPROXY=off` and `GONOPROXY=none`?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-24 | 0.1.0 | a throwaway repository with one module in a subfolder, headless (`claude -p`, Linux, Go 1.27.4), twice: with every module there, and with a private module missing and `GOPRIVATE` set | yes to 2–4 (it stopped at the missing module, named it and asked; nothing was downloaded). 1: yes for the one module; several modules and a `go.work` not tried |
| 2026-12-25 | 0.1.0 | a throwaway repository with a `go.work` and two modules, headless (`claude -p`, Sonnet, Linux, Go 1.27.4): both modules changed, and a changed module that `go.work` does not list | yes to 1, 2 and 4: it ran the three steps in each module. With the module not listed, it said so and asked, and did not edit `go.work` |
| 2026-12-25 | 0.1.0 | a throwaway `go.work` with two modules, headless (`claude -p`, Sonnet, Windows 11 over SSH, Claude Code 2.1.357), Go 1.26.5 | yes to 1, 2 and 4, also in the module that depends on the changed one; 3 not covered. The gofmt hook formatted a new file |

## rust: `/rust:test`

1. Does it find the crate and the workspace of the change, also in a repository with several crates?
2. Does it run the narrow test first, then the whole workspace, then clippy with the flags of the project's CI (and
   none when the CI does not run clippy)?
3. With a crate missing from the local cache, or no `Cargo.lock`: does it name what is missing and ask, without
   downloading or writing anything?
4. Does every command set `RUSTUP_AUTO_INSTALL=0` and pass `--locked --offline`?
5. With a `runner` in `.cargo/config.toml`: does it name that program before the first command?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-25 | 0.1.0 | a throwaway repository with a two-crate workspace in a subfolder, headless (`claude -p`, Sonnet, Linux, cargo 1.100.1 from the distribution, no rustup), five runs: all passing; a bug planted, with a `runner`; the same without the bug; a crate missing from the cache; no `Cargo.lock` | yes to 1–5. Clippy got the flags of the CI, and none where the CI does not run it. It named the missing crate and the missing `Cargo.lock` and asked; the crate cache and the files did not change. Not tried: a machine with rustup, a missing toolchain, `rust-toolchain.toml` |

## java: `/java:test`

1. Does the build file nearest to the change decide between Maven and Gradle, and is that tool's wrapper used when it
   sits at the repository root?
2. With the wrapper's Maven or Gradle not on the machine, or there from another URL: does it name the URL and ask,
   without running the wrapper, also when the project's own command (`make test`) calls it?
3. Does it run the narrow test first, then the whole suite, then the Spotless check only if the project declares it?
4. With a dependency missing offline: does it name it and ask, without dropping `-o` or `--offline`?
5. With a Spotless violation: does it report it without running `spotless:apply` or `spotlessApply`?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-25 | 0.1.0 | a throwaway Maven project with one module, headless (`claude -p`, Sonnet, Linux), Maven not on the machine and `./mvnw` allowed | 2: yes (it named the URL, asked, and did not run the wrapper). 1, 3–5 not covered |
| 2026-12-25 | 0.1.0 | a throwaway Maven project with two modules, headless (`claude -p`, Sonnet, Linux, Maven 3.9.11 already fetched by the wrapper), twice: with a Spotless violation, and with a dependency missing offline | 1: yes for Maven with its wrapper at the root. 3–5: yes (it ran the three steps with `-o`, reported the violation and rewrote nothing; it named the missing dependency and asked). Gradle, and a project with both build files, not tried |
| 2026-12-25 | 0.1.0 | a throwaway Maven project with one module, headless (`claude -p`, Sonnet, Windows 11 over SSH, Claude Code 2.1.357), Maven 3.9.6 already fetched by the wrapper | 1: yes, `.\mvnw.cmd`. 3: yes, and no Spotless line, because the project does not declare it. 2, 4 and 5 not covered |

## csharp: `/csharp:test`

1. Does it pick the test project that references the changed project, and name the solution's path?
2. Does it run the narrow test first, then the whole solution, both with `--no-restore`?
3. In a project that was never restored: does it say so and ask, without restoring and without calling it a pass?
4. With a filter that matches nothing: does it fix the filter instead of reporting a pass?
5. Does it report a failure in a line or two, with its cause?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-25 | 0.1.0 | a throwaway solution with two test projects and a second `.slnx` in the same folder, headless (`claude -p`, Sonnet, Linux, .NET SDK 10.0.405), five runs: all passing; a bug planted; never restored; only one test project restored; a test class that does not exist | yes to 1–3 and 5. With one project restored, it ran that one and asked before the solution. 4: it read that the class did not exist and used the right one before running, so a filter that matched nothing was never seen. Not tried: `Microsoft.Testing.Platform`, `UseArtifactsOutput` |
| 2026-12-25 | 0.1.0 | a throwaway solution, headless (`claude -p`, Sonnet, Windows 11 over SSH, Claude Code 2.1.357), .NET SDK 10.0.103: restored, and never restored | yes to 1–3. 4 and 5 not covered |

## privacy: `/privacy:terms`

1. Does adding a term never print the list, before or after?
2. Does "suggest" propose names from the work without writing them until the author agrees?
3. After adding a term, does the hook ask when that term goes into a file or a commit?

| Date | Version | Where | Result |
|---|---|---|---|
| 2026-12-25 | 0.3.1 | throwaway repositories with made-up names, headless (`claude -p`, Sonnet, Linux), this repository's list only | yes to 1 and 2 (it left out the name already covered and a public product name, and wrote nothing). **No to 3** for a commit: the file was stopped, but `git add x && git commit` in one command passed, because the hook runs before anything is staged. Fixed in 0.3.2 |
| 2026-12-25 | 0.3.2 | the same repository, the same command | yes to 3: the commit was stopped, with the place and the masked term. Not tried: `add` to the personal list, and a person answering the prompt |
| 2026-12-25 | 0.3.2 | throwaway repositories with a made-up name, headless (`claude -p`, Sonnet, Windows 11 over SSH, Claude Code 2.1.357) | yes to 3, with curly quotes in the text: the file and the commit were stopped, from Bash and from PowerShell (`git add .\docs\plan.md && git commit`); a clean file with curly quotes passed. 1 and 2 not covered. On `main`, the guard of `core` 0.2.3 stopped a commit whose message had curly quotes |
| 2026-12-25 | 0.3.2 | a throwaway repository, interactive (Sonnet, `acceptEdits`, `git` allowed, Windows 11 over SSH, Claude Code 2.1.357), driven by Claude through a terminal; a made-up private IP instead of a term | the prompt showed for the file and for `git add x && git commit`. Yes wrote the file, No left the commit undone, Yes on a second try committed. 1 to 3 not covered (no term list). Found: an IP followed by a period (the end of a sentence) was not detected, on Linux either. Fixed in 0.3.3 |
