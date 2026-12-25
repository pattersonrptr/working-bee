# 0008. What gets an eval, and what gets a manual check

Date: 2026-12-08. Status: accepted.

## Context

Phase 6 promises evidence: "improves X by Y points at Z tokens". `claude plugin eval` (CLI 2.1.331) runs a
suite of cases against a plugin and, by default, also against a no-plugin baseline, then reports the score delta.
Each case is a `prompt.md` (or `case.yaml`) plus graders (`graders/*.md`, an LLM judge on `haiku` by default), and
runs 3 times unless told otherwise. Facts checked on 2026-12-08:

- The eval dir lives **below the plugin** (`plugins/<name>/evals/`), not at the repository root.
- Each run is a full `claude` child on the credential of whoever runs it: a subscription's usage limit or an API
  key's bill, the same as a working session. Runs cannot stop to ask the user anything.
- Tools that change things (`Bash`, `Write`, `Edit`) are gated unless the operator grants them; setup scripts run
  only with `--scaffold`.

Not everything in the marketplace fits that shape. Hooks are deterministic code; several skills create GitHub
issues and PRs, or stop for the user's approval by design. Writing evals for those would cost runs and prove
nothing the existing tests and real-project validations do not already prove.

## Decision

1. **A component gets an eval only if all of these hold:**
   - **Model behavior is the claim.** The component changes what the model does (a skill or an agent). Hooks are
     code; their proof is the subprocess tests in `tests/`, where every rule must block and must pass.
   - **The input fits in a fixture.** A few files in the case folder, no network, no GitHub, no external service.
   - **It runs without a human.** No approval step in the middle (`/slice` and `/deliver` stop on purpose).
   - **The output can be graded as a fact.** "Found the planted off-by-one", "added one line under the right
     heading", not "the plan is good".
   - **The baseline means something.** Without the plugin, a plain request would plausibly get a different
     result. If plain Claude already does it right, the delta is noise.
2. **Everything else gets a manual binary check:** a short list of yes/no questions answered in a real session,
   with the date, in `docs/manual-checks.md`. The phase validations already recorded in the roadmap count as the
   first run.
3. **Where things run.** Suites live in `plugins/<name>/evals/`. They are not part of the default CI: every run
   spends someone's credential (subscription usage or API billing), and a pull request should not spend it without
   being asked. They run on demand, locally with any credential, before a tagged release; the numbers in the README
   name the date, the model and the CLI version. A CI job that runs them on manual trigger, with an API key stored
   as a secret, can come later if someone needs it.
4. **Applying the criteria today:**

   | Component | Proof | Why |
   |---|---|---|
   | `dev-workflow:review` | **eval** (first) | a diff with a planted bug; graded on "found it" and "no invented findings" |
   | `core:audit-settings` | **eval** | fixture settings with a fake token and an over-broad permission; graded on each one found |
   | `memory:learn` | **eval** | a correction plus a fixture `AGENTS.md`; graded on one new line, in the right section |
   | `memory:gotcha` | **eval** | a described surprise; graded on symptom, cause, fix and date being present |
   | `memory:agents-md` | eval later | output is a whole file; only after the first four are cheap and stable |
   | hooks (`core`, `python-backend`, `privacy`) | tests | deterministic; already must-block and must-pass |
   | `bootstrap` | manual | interviews the user about stack and hats |
   | `dev-workflow:plan`, `slice`, `deliver` | manual | GitHub and approval steps; validated in Garimpei (phases 4 and 5) |
   | `dev-workflow:quiz` | manual | interactive by design; still waiting for its real-session check |
   | `dev-workflow:dependabot-triage` | manual | needs real Dependabot PRs; still waiting for its real-session check |
   | `python-backend:test`, `privacy:terms` | manual | depend on the machine (runner, term files outside the repo) |

   The roadmap listed `core`'s guardrails as an eval candidate. They are dropped: a baseline run would only show
   whether plain Claude chooses not to run a command, while the hook tests already show the command cannot run.

### Update 2026-12-20: `fluency:session-coach`

`/fluency:session-coach` reviews how the user collaborated with the AI in a session. It gets **an eval and a manual
check**. The eval holds because the skill also reads a session saved with `/export`: that file is the fixture, no
human is needed, and the output can be graded as facts ("reported the constraint that came only as a
correction", "said there is no evidence for Diligence"). The baseline means something: asked plainly, the model
tends to find something for every D and to end with a list. Real use reviews the session in context, which no
fixture reproduces, so that path is a manual check.

### Update 2026-12-25: the language hats

The test skills of `typescript`, `go`, `rust`, `java` and `csharp` stay **manual**, like `python-backend:test`: they
depend on the toolchains and package caches of the machine. The hooks, `shell`'s included, are covered by tests.

## Consequences

- Phase 6's README numbers cover four skills, not the whole marketplace. The README says so, and links this ADR
  and `docs/manual-checks.md` for the rest.
- Each case costs about 6 runs (3 with, 3 without) plus the judge calls. Suites start with 2 or 3 cases per skill
  and grow only when a case catches something.
- A skill that later loses its approval step or its GitHub dependency can move from manual to eval; that change is
  recorded here as an update, not a new ADR.
