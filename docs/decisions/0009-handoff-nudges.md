# 0009. Session handoff: a skill, nudged by hooks

Date: 2026-12-20. Status: accepted.

## Context

`/memory:session-handoff` saves where a session stopped and resumes from it. The author wanted both to happen
without asking. The hooks reference (https://code.claude.com/docs/en/hooks, checked 2026-12-20) says:

- No hook can make a skill or a slash command run. `initialUserMessage` exists, but only for `-p`, the Agent SDK,
  the VS Code extension and cloud sessions.
- `SessionStart` stdout becomes context (matchers `startup`, `resume`, `clear`, `compact`, `fork`).
- `SessionEnd` runs after the session is over: it cannot block, its output is discarded, and the whole event has
  a 1.5-second budget by default. The model never sees it, so it cannot write "what is left".
- `Stop` can block and send a reason back, but it runs after **every** response, not at the end of a session.
- `UserPromptSubmit` can add `additionalContext` to the prompt.

## Decision

1. The skill does the work; hooks only add one line of context. Its triggers in the description stay the main
   path.
2. `SessionStart` (startup, resume, clear) points to the handoff file when it exists. It checks existence only
   and never reads the file. Not on `compact`: the summary already carries the same session.
3. `UserPromptSubmit` adds a reminder when a short prompt (200 characters or less) reads like a goodbye, in
   Portuguese or English. Phrases that are also work requests ("wrap up the error", "vamos parar de usar X") do
   not match, and tests prove it.
4. No `Stop` hook: blocking after every response to save progress costs a turn each time. No `SessionEnd` hook:
   it could only write a mechanical snapshot. Instead, `resume` compares the file's recorded HEAD with `git log`,
   which also covers a session closed without a word.
5. The hooks read the handoff path from `memory.handoff` in `.claude/working-bee.json` (ADR 0003), default
   `docs/HANDOFF.md`. A path that is absolute or leaves the project falls back to the default.

## Consequences

- Closing the terminal saves nothing; the next `resume` finds the commits the file missed and says so.
- Every prompt starts a Python process (tens of milliseconds once `run.sh` has cached the interpreter); no tokens
  unless a phrase matches.
- The phrase list will miss some goodbyes. When one is missed often, add it with a test that must match and one
  that must not.
