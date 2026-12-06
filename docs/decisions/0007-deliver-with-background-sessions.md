# 0007. `/deliver` runs each slice in its own background session

Date: 2026-12-06. Status: accepted.

## Context

Phase 5 needs a way to build independent slices at the same time, each in its own pull request. `/slice` already
does one slice well, and it **stops in the middle**: the author approves the tests before any code is written.
Whatever runs slices in parallel must keep that stop.

Claude Code offers three ways to run work in parallel (docs checked on 2026-12-06, CLI 2.1.337):

| Option | Parallel? | Can stop for the author? | Isolation |
|---|---|---|---|
| Subagents in one session (one message, several Agent calls; `isolation: "worktree"`) | yes | no: a subagent cannot ask the user | a worktree per call, branched from the default branch |
| Workflows (`workflows/*.js`, `agent()`, `parallel()`) | yes, up to 16 agents | no: "no mid-run user input" | none of its own |
| Background sessions (`claude --bg`, listed by `claude agents`) | yes | yes: a session that asks shows as waiting, and the author attaches | a worktree under `.claude/worktrees/` by default |

Agent teams were also considered. They are experimental, interactive only, and teammates share one checkout
("two teammates editing the same file leads to overwrites").

## Decision

`/dev-workflow:deliver <issue> <issue> ...` starts one background session per issue. Each session runs the
unchanged `/dev-workflow:slice <issue>` in its own worktree. The author approves each slice's tests by attaching to
its session (`claude agents`, `claude attach <name>`). `/deliver` itself:

1. **Checks independence first.** An issue that depends on another open issue is not started. Two issues that
   touch the same files may start, with a warning that the second PR will need `main` merged in after the first
   merges.
2. **Starts the sessions** with `claude --bg -w slice-<issue> --name slice-<issue> "/dev-workflow:slice <issue>"`,
   after showing the commands. `-w` creates the worktree up front (see Consequences). It starts no more than three
   at a time without asking, because each session costs as much as a full `/slice`.
3. **Reports status** on request (`/dev-workflow:deliver status`): each session's state from
   `claude agents --json`, each branch's pull request from `gh pr list`. When a pull request merges, it says which
   other branches need `main` merged in, and how to ask their sessions to do it.

The sessions keep their default permission mode. `/deliver` never loosens it: a session that needs a permission
waits for the author like any other.

## Consequences

- `/slice` stays the one place where a slice's rules live. `/deliver` is short, because it only splits, starts and
  reports.
- The author moves between sessions to approve tests. Several approvals happen in several places, not in one
  table. That is the price of keeping the stop.
- Background sessions need the folder to be trusted once interactively; in a script, an untrusted folder fails
  with "Workspace not trusted" (verified 2026-12-06).
- A background session without `-w` starts in the main checkout and moves to a worktree only before its first
  file edit (verified 2026-12-06). `/slice` switches branches before it edits anything, so without `-w` it would
  move the author's checkout, and parallel sessions would share it.
- Background sessions have their own git habits in the docs (they commit, and may push and open draft pull
  requests on a branch other than the default). In the real test (Garimpei, 2026-12-06) both sessions asked
  before pushing and before merging: `/slice`'s rule won.
- One tab is enough: `claude agents` lists the sessions and opens any of them. The first real test used one tab
  per session, which the author found tiring.
- Subagents with `isolation: "worktree"` and workflows remain good for parallel work that needs no stop: search,
  review, audits.
