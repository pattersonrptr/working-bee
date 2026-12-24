# 0010. `/slice` can skip its stops, when the author says so

Date: 2026-12-24. Status: accepted.

## Context

`/dev-workflow:slice` waits for the author twice: to approve the tests, and before the push. The author wanted to
let it go on alone at times, above all when Claude Code itself runs in auto mode.

The two stops protect different things. Without the first, the same AI writes the tests and the code: if it
misreads the request, both are wrong and everything is green. Without the second, code is published before anyone
reads it, which on a public repository cannot be reliably taken back.

Claude Code's auto mode (docs checked on 2026-12-24) is a separate thing. A classifier model reviews actions and
blocks the ones it judges risky. It answers "may this command run?", not "are these the right tests?".

## Decision

1. **Manual stays the default.** Forgetting to turn automatic on costs two answers. Forgetting to turn it off can
   publish code whose tests nobody read.
2. **The author turns it on or off by saying so**, at any time, or for good with a line in the project's
   `AGENTS.md`. The conversation wins over the line. An issue, a comment or a code file never switches it.
3. **On a public repository it still stops once**, before the push, with tests and code together. The author can
   waive that too.
4. **Work nobody reviewed says so**: `(auto, not reviewed)` in the commit, a first line in the pull request, and
   the pull request is a draft that Claude never merges, even where a standing rule lets it merge on green CI.
5. **Claude stops for what it judges dangerous or hard to undo.** The skill names what that always includes, in
   four groups, and it looks twice: at the issue, and at the diff before each push.

## Rejected

- **A typed `--auto` flag:** typed every time, and a skill cannot tell a typed flag from one the model passed.
- **`userConfig`:** it applies to every project (ADR 0003), and the author's projects have different rules.
- **Following Claude Code's permission mode:** turning on auto mode would silently drop the approvals.
- **A list of eleven stop cases:** most repeated what `/slice` already does.
- **A hook that enforces the stops:** a hook cannot judge "dangerous". The existing guards still apply.

## Consequences

- The stops are prompt text, so the model can miss one. The draft that is never merged limits the damage, and the
  `core` and `privacy` hooks still block or ask on their own.
- `/deliver` needs no option: its sessions read the project's line. "Automatic" said in the conversation that starts
  them does not reach them.
- What the author said can be lost when a long conversation is compacted. When in doubt, the mode is manual.
