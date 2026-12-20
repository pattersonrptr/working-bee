# fluency

Practice working with AI, the way `/dev-workflow:quiz` practises understanding code. At the end of a session,
`/fluency:retro` looks back at how you collaborated with Claude and tells you what to change next time.

## Install

```
/plugin install fluency@working-bee
```

## Skills

| Skill | What it does |
|---|---|
| `/fluency:retro [exported session]` | Reviews the session in context (or a file saved with `/export`) through the 4Ds: **Delegation** (what you handed over), **Description** (product, process and performance: what came up front and what came only as a correction), **Discernment** (what you checked, and what you took on Claude's word) and **Diligence** (what you shared and shipped). One or two observations per D, each with a quote from the session; a D with no evidence says so. Ends with one thing to do differently. Read-only. |

Run it before the session is compacted: after compaction, only a summary of the early part is left, and the retro
says so. To review an older session, save it with `/export` first and pass the file.

An observation that is really a project rule, not a habit, is offered to `/memory:learn`. Code you accepted but
could not explain is sent to `/dev-workflow:quiz`.

## Credit

The 4Ds (Delegation, Description, Discernment, Diligence) are from the
[AI Fluency framework](https://aifluencyframework.org/) by Rick Dakan and Joseph Feller, licensed CC BY-NC-SA 4.0.
This plugin uses the names of the competencies only; its questions and wording are its own.

Depends on [`core`](../core/), which is installed with it.
