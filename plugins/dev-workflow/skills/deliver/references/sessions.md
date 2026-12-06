# Background sessions: commands and states

From the Claude Code docs (agent view, worktrees), checked on 2026-12-06 with CLI 2.1.337. Agent view is a
research preview: re-check the docs when a command fails.

## Commands

| Goal | Command |
|---|---|
| start a slice | `claude --bg -w slice-<n> --name slice-<n> "/dev-workflow:slice <n>"` |
| list sessions (for scripts) | `claude agents --json` (`--all` adds finished ones) |
| list sessions (for people) | `claude agents` |
| see all and answer any, from one tab | `claude agents` (Enter opens a session, `←` goes back) |
| open one directly | `claude attach slice-<n>` (`←` back to the list, `Ctrl+Z` back to the shell; never `/exit`) |
| recent output | `claude logs slice-<n>` |
| send a follow-up | `claude --resume <sessionId> --bg "<prompt>"` |
| stop one | `claude stop slice-<n>` |
| remove a finished one and its worktree, when safe | `claude rm <id>` (refuses while the worktree has uncommitted changes; keeps the branches) |
| delete a merged branch | `git branch -d <branch>` and `git branch -d worktree-slice-<n>` |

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

Verified on 2026-12-06 (CLI 2.1.337):

- `claude --bg -w slice-<n>` starts the session in `.claude/worktrees/slice-<n>/`, on branch `worktree-slice-<n>`,
  branched from the default branch on the remote (`worktree.baseRef: "fresh"`). `/slice` then creates the issue's
  branch there; the main checkout does not move.
- Without `-w`, the session starts in the main checkout and only moves to a worktree before its first file
  edit. Commands before that (`git switch`) would run in the author's checkout.
- The session uses the author's default permission mode.
- Keep `.claude/worktrees/` in `.gitignore`, or the main checkout shows the worktrees as untracked files.

## After a merge: update the other branches

When slice A's PR merges and slice B's PR is still open, B may conflict with the new `main`. The follow-up for B:

```
claude --resume <B's sessionId> --bg "main changed: PR #<A> merged. Merge origin/main into this branch (no rebase), fix conflicts without touching the approved tests, run the tests, and ask before pushing."
```

A conflict inside an approved test file is the author's decision, as in `/slice`.

Before the branch is pushed, a rebase onto `origin/main` is fine and keeps the history short; the approval
commit gets a new hash: check that its test files match the old commit's (`git diff --stat <old> <new> -- <files>`
prints nothing) and give QA the new hash. After the push, merge, never rebase.

## Environment

- A worktree starts without `node_modules`, `.venv` or `.env`: each session installs dependencies, and anything
  that needs `.env` (test accounts) is missing.
- Two sessions that start the Docker stack fight over the same host ports. One end-to-end check at a time; a
  session that sees the ports taken should wait.
- A stack started from a worktree uses that worktree's files. Restart it from the main checkout before removing
  the worktree, naming only the services that were running (`docker compose up -d <service> ...`): a bare
  `up -d` starts every service, schedulers included.
- Containers running as root leave root-owned files in a bind-mounted worktree, and `claude rm` fails. Remove
  them with the same image: `docker run --rm -v "$PWD/.claude/worktrees:/w" --entrypoint rm <image> -rf /w/<name>`.

## Cost

Each session is a full `/slice`: tests, implementer, QA and a four-agent review. Two slices in parallel cost about
twice one slice; they save waiting time, not tokens.
