---
name: session-coach
description: Reviews how the user collaborated with the AI in a work session, through the 4Ds of AI Fluency (Delegation, Description, Discernment, Diligence). Each observation quotes the session as evidence, a D with no evidence is said to have none, and the review ends with one thing to do differently next session. Read-only. Use when a work session ends and the user wants a look back, when the user asks how they worked with Claude, what to improve in their prompting or AI use, for a retro or a 4D review of a session or of an exported transcript, or runs /session-coach. Not for saving where the work stopped (that is /memory:session-handoff).
argument-hint: "[path to a session exported with /export]"
allowed-tools: Read
---

# Session coach: how did this session use AI?

Source: `$ARGUMENTS`. With a path, read that file (a session saved with `/export`, or any plain transcript).
Without one, review the conversation in this context, before this request. Nothing is edited.

This judges the **user's** collaboration, not the code (`/dev-workflow:quiz` tests the code) and not Claude's
quality, except where the user accepted or corrected it. The 4Ds come from the AI Fluency framework by Rick
Dakan and Joseph Feller; what to look for under each is in [references/rubric.md](references/rubric.md). Read it
first.

## 1. Gather, silently

- If the context holds a compaction summary, only what came after it is the real session. Say so at the top and
  judge only that.
- Walk the session in order. Mark each user message that adds a goal, context, a constraint, a format or a way of
  working **after** Claude produced something, and keep it only if Claude had to redo work because of it. That
  is the material for Description. Mark each place where Claude
  claimed a result (done, tests pass, fixed) and what the user did next. That is the material for Discernment.
- Every observation needs a short quote from the session, a few words, exactly as written. No quote, no
  observation. Mask secrets and personal data in a quote (`sk-…`, `[name]`).

## 2. Report

In the user's language. For each D, at most two bullets: the observation in one sentence, then the quote and
who said it. Lead with what to improve; a strength is worth a bullet only with its own evidence. A bullet must
be worth acting on: no minor nits to fill a D. If the session shows nothing about a D, write "No evidence in
this session" and move on. Never fill a D to look complete.

Then **Next session**: exactly one concrete thing to do differently, taken from the observation that cost the
most (turns, rework, risk). One action in one sentence, not several joined with "and"; something the user can
do in the first message.

## 3. Hand off, only when it fits

- An observation that is a fact about the **project** (a convention, a command, a constraint every session needs)
  rather than about the user's habits: offer to save it with `/memory:learn`. Do not write it yourself.
- The user accepted code they could not explain: suggest `/dev-workflow:quiz` on the change. Do not quiz here.
