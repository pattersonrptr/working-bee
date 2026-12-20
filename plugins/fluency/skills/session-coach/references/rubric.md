# What to look for under each D

The four competencies are from the AI Fluency framework by Rick Dakan and Joseph Feller
([aifluencyframework.org](https://aifluencyframework.org/), CC BY-NC-SA 4.0). The names are theirs; the
questions below are this plugin's own reading of them for a coding session in Claude Code.

## Delegation: what was handed over, and was it the right part?

- **Goal first.** Did the user say what done looks like before Claude started, or did the goal take shape
  through Claude's attempts?
- **Too much.** Did Claude make a decision that was the user's to make (a trade-off, a scope cut, a naming or
  product choice, a push or a merge) with no ask from either side?
- **Too little.** Did the user do by hand, or dictate step by step, work Claude could have done from one clear
  request (renaming across files, writing the obvious test, reading logs)?
- **Right tool.** Was this a task for the AI at all, or would a command, a script or a quick look have been
  faster and surer?

## Description: what Claude was told, and when

Three things a request can carry. Note which ones were missing at the start:

| Kind | What it covers | Example of a late arrival |
|---|---|---|
| **Product** | the output: its shape, format, audience, where it goes, what counts as done | "no, I wanted a table", "this is for the README" |
| **Process** | how to get there: constraints, files to touch or leave alone, tools, versions, steps | "standard library only", "don't touch the migrations" |
| **Performance** | how Claude should behave while working: ask first or act, length, language, pace | "stop asking, just do it", "one step at a time" |

- **Late means rework, not iteration.** Count a late arrival only when both hold: the user knew it before the
  first attempt (a constraint of the project, a format they had in mind), and its absence made Claude build
  something that had to be redone or thrown away. A fact the user gives in answer to something Claude's work
  revealed, with nothing to redo, is normal iteration, even if the user knew it all along: do not count it.
- Repeated corrections of the same kind are worth more than one: they are a habit, or a project rule missing
  from `AGENTS.md` (offer `/memory:learn`).

## Discernment: how the result was checked

- **On the AI's word.** Claude said "tests pass", "fixed", "this works", and the user moved on (commit, merge,
  next task) without output in the session that shows it: no test run, no command result, no diff read.
- **Checked the product, not the process.** The result looked right, but nobody asked how Claude got there
  (what it assumed, what it skipped, what it did not run).
- **Risk-sized review.** Changes touching money, security, data or deletion deserve a closer look than a typo.
  Did the check match the risk?
- **A good catch** (the user spotted a wrong claim or a bad assumption) is a strength worth one bullet, with
  the quote.

## Diligence: responsibility for what was shared and shipped

- **What went in.** Secrets, tokens, personal data or private names pasted into the session, or written into
  files that are committed.
- **What went out.** Was anything published, pushed, posted or sent? Was it read first, by the user? Where it
  matters (a PR, a post, work for someone else), is the AI's part stated honestly?
- **Ownership.** The user stays the one who answers for the result. "Claude did it" is not a review.
- Many sessions publish nothing and touch no sensitive data. Then there is no evidence for Diligence. Say so.

## Out of scope

- Whether the code is good: `/dev-workflow:review`.
- Whether the user understands the code: `/dev-workflow:quiz`.
- Claude's own mistakes, except as the thing the user accepted or caught.
