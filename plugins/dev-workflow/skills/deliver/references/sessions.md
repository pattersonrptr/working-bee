# Background sessions: commands and states

From the Claude Code docs (agent view, worktrees), checked on 2026-12-06 with CLI 2.1.337. Agent view is a
research preview: re-check the docs when a command fails.

## Commands

| Goal | Command |
|---|---|
| start a slice | `claude --bg --name slice-<n> "/dev-workflow:slice <n>"` |
| list sessions (for scripts) | `claude agents --json` (`--all` adds finished ones) |
| list sessions (for people) | `claude agents` |
| open one, to answer it | `claude attach slice-<n>` |
| recent output | `claude logs slice-<n>` |
| send a follow-up | `claude --resume <sessionId> --bg "<prompt>"` |
| stop one | `claude stop slice-<n>` |
| remove a finished one and its worktree, when safe | `claude rm <id>` |

Never read `~/.claude/jobs/`: the docs say it is not a stable interface.

## States in `claude agents --json`

| `state` | Meaning | What the author does |
|---|---|---|
| `working` | busy | nothing |
| `blocked` | waiting for the author: test approval, a permission, the push question | `claude attach slice-<n>` |
| `done` | finished its turn: the PR is open, or it stopped with a report | read it; check the PR |
| `failed`, `stopped` | ended without finishing | `claude logs slice-<n>`, then decide |

Other fields used: `name`, `id`, `sessionId`, `cwd`, `waitingFor`.

## Worktrees

A background session works in its own worktree under `.claude/worktrees/`, branched from the default branch on
the remote (`worktree.baseRef: "fresh"`). `/slice` then creates the issue's branch there. Make sure
`.claude/worktrees/` is git-ignored, or the main checkout shows the worktrees as untracked files.

## After a merge: update the other branches

When slice A's PR merges and slice B's PR is still open, B may conflict with the new `main`. The follow-up for B:

```
claude --resume <B's sessionId> --bg "main changed: PR #<A> merged. Merge origin/main into this branch (no rebase), fix conflicts without touching the approved tests, run the tests, and ask before pushing."
```

A conflict inside an approved test file is the author's decision, as in `/slice`.

## Cost

Each session is a full `/slice`: tests, implementer, QA and a four-agent review. Two slices in parallel cost about
twice one slice; they save waiting time, not tokens.
