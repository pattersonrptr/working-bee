---
name: session-handoff
description: Saves where a work session stopped (what was done, what is still open, the next slice of the plan, as checkboxes) to the project's handoff file, and resumes from it in a new session by proposing the next slice. Use when the user wraps up ("wrap up", "let's stop for today", "vamos parar por hoje", "encerra por aqui", "salva o progresso") or comes back ("where did we stop?", "onde paramos?", "continua de onde parei", "resume"), or runs /session-handoff. Not a review of how the session went (/fluency:session-coach) and not the work on a slice (/dev-workflow:slice).
argument-hint: "[save | resume]"
allowed-tools: Read, Glob, Bash(git status *), Bash(git log *)
---

# Session handoff: save where we stopped, resume from there

Mode: `$ARGUMENTS`. `save` when the user is wrapping up, `resume` when a session starts or the user asks where
things stopped. With no argument, decide from the request. "Where did we stop?" late in a session that already
did work is ambiguous: show the state in short and ask whether to save it, never save on your own.

**The file:** `memory.handoff` in `.claude/working-bee.json` if set, otherwise `docs/HANDOFF.md`. Writing it
asks the user's permission (Write and Edit are not pre-approved). Never commit it: the user does.

## Save

1. **Gather, silently.** From this conversation: what was done, what was decided, what was verified and what was
   only assumed. Run `git status --short` and `git log --oneline` since the HEAD the current file records (or the
   last 10 commits). Read the plan the work follows, if any (a `docs/plan/` file, an issue).
2. **No file yet? Always ask where it should live, and wait for the answer**, even when another memory (auto
   memory, a notes file) already holds the same state: list that as one option ("no file, keep it in <that
   memory>") and let the user choose. Recommend `docs/HANDOFF.md`, and offer to record a different path as
   `memory.handoff` in `.claude/working-bee.json`. Only then read
   [assets/handoff-template.md](assets/handoff-template.md) and start from it.
3. **Rewrite `## Current`**, following the template: date, branch, HEAD (short hash), then
   - **Done** as `[x]`, only what really happened in this session;
   - **Open** as `[ ]`: everything unfinished. Every `[ ]` of the previous handoff that was not done comes back
     here, never dropped silently; drop one only if the user said so, and say which;
   - **Next slice**: one small step, as `[ ]` items. When a plan or issue already holds it, link it instead of
     copying it;
   - **Decisions** the user made, and **Verified / assumed**.
4. **Add one line to `## History`** (`- YYYY-MM-DD: <what the session did>`). Keep the last 10 lines.
5. Write it, then reply with the path and three lists: Done, Open and **Next slice**. Never leave the Next slice
   out; if nothing is planned, propose one and mark it as a proposal. Nothing else.

## Resume

1. **Read the file.** If there is none, say so and offer to save a first one from `git log` (the Save steps).
2. **Check it against git.** Commits after the recorded HEAD mean the last session ended without a handoff: list
   them, and treat them as done work the file does not know about. Uncommitted changes count the same way.
3. **Open items first.** Show the `[ ]` items under Open. Each one must be done, still wanted, or dropped by the
   user before anything new is proposed. Do not propose the next slice past an open item the user has not
   answered.
4. **Propose one slice:** the Next slice of the file (or the next one of the plan, if that one is done), as `[ ]`
   items, with why it comes next. Ask whether to start. If it comes from a plan or an issue, suggest
   `/dev-workflow:slice` to build it.

Read-only until the user agrees: resuming never edits the file. The next Save brings it up to date.
