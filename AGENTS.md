# working-bee — rules for agents

A Claude Code plugin marketplace. Plugins live in `plugins/<name>/`; the catalog is `.claude-plugin/marketplace.json`.
Read `docs/roadmap.md` (goals, phases and status) and `docs/concepts.md` (how Claude Code fits together) before planning.

## Commands

- Tests: `python -m pytest -q`
- Manifests: `claude plugin validate . --strict` and `claude plugin validate plugins/<name> --strict`
- Privacy check: `python -I tools/privacy_check.py --all` (runs as pre-commit once `git config core.hooksPath .githooks`)
- Help catalog: `python -I tools/build_help_catalog.py` after changing a skill, agent, hook docstring or manifest
  (`/core:help` reads it; a test fails when it is stale)

## Always

- Hooks are Python 3.10+, standard library only, run through `plugins/core/hooks/run.sh`.
- Every hook rule gets a test that **must block** and one that **must pass**, running the hook as a subprocess with real event JSON.
- In tests, build secret-shaped fixtures (private-key headers, tokens) by concatenating split parts at runtime, never as one literal: `tools/privacy_check.py` scans test files too and blocks the commit.
- Hooks fail open on unexpected errors (`WORKING_BEE_DEBUG=1` re-raises), except explicit guards.
- Docs, code and commit messages in English. Keep `SKILL.md` short; details go in `references/`.
- After an eval has run, change a case's fixture or grader only with the reason written in that plugin's
  `evals/README.md`: the same AI wrote the skill and the tests and reads the failures, so an unrecorded change can
  fit the test to the skill.
- A surprise that cost time goes to `docs/gotchas.md` (with the date it was verified); a decision goes to `docs/decisions/`.
- Bump the plugin's `version` when its behavior changes.

## Ask first

- Pushing, opening PRs, publishing or tagging releases.
- Adding a plugin, a dependency, or a network call.
- Loosening a guard's default (fewer blocks, fewer prompts).

## Never

- Add third-party code or text without a compatible license and credit.
- Commit secrets, personal data or private names (the privacy check enforces it; never `--no-verify`).
- Write hooks that block everything on unexpected input, or that read anything but the event JSON on stdin
  (exceptions: `.claude/working-bee.json`, ADR 0003; the privacy term lists, ADR 0004; in language hooks, the edited
  file and its tools' configuration, ADR 0011).
