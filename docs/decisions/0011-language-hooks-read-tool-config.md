# 0011. Language hooks may read the project's tool configuration

Date: 2026-12-25. Status: accepted.

## Context

`AGENTS.md` lets a hook read only the event on stdin, with two exceptions: `.claude/working-bee.json`
([ADR 0003](0003-project-settings-file.md)) and the privacy term lists ([ADR 0004](0004-privacy-term-lists.md)).
The rule keeps hooks predictable: what they do depends on the call, not on whatever is on the disk.

The language plugins run the project's own formatter or linter after an edit. To know whether the project uses one,
and how to call it, they have to look: at `.editorconfig` for shfmt, `package.json` for ESLint, `Cargo.toml` for the
Rust edition, the .NET tool manifest for CSharpier.

## Decision

A language plugin's edit hook may also read, inside the project:

1. **the file that was just edited;**
2. **the files that say which tool runs on it, and how:** the tool's configuration, the package or tool manifest,
   and source files that change how the edited one is formatted (a Rust parent module).

These files are data. The hook takes from them only what it needs to choose the tool and its arguments, never runs a
command written in them, and never copies their text into what it tells Claude. Each plugin's README lists what its
hook reads.

A lookup may go above the project root only where the tool itself does, and ignoring it would be unsafe
(`rust-toolchain.toml` can choose the program that runs) or give a wrong result (the edition in the `Cargo.toml` of
the workspace).

## Rejected

- **One exception per plugin:** the same decision six times.
- **Settings in `.claude/working-bee.json` instead:** every project would repeat what its own files already say.
- **Dropping the rule:** guards still have no reason to read anything else.

## Consequences

- The tools themselves read more than the hook does, and some of their configuration is code (`eslint.config.js`).
  This decision is about what the hook reads. What the tools run is in each plugin's README.
- A hook that needs any other file needs a new decision.
