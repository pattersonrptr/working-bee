---
name: test
description: Runs the Rust tests of the crate that changed, the narrowest relevant test first, then the whole workspace, then clippy with the flags the project's CI uses, without downloading anything, and reports failures briefly with their cause. Use when Rust code changed and needs checking, before a commit or a pull request, when the user asks to run the Rust tests, or when the user runs /rust:test.
argument-hint: "[crate or test name; empty for the tests related to the change]"
allowed-tools: Read, Grep, Glob
---

# Run the Rust tests

Input: `$ARGUMENTS`. If empty, start from the tests related to what changed in this conversation (or in `git diff`).

## 1. Find the workspace, the crate and the flags

The project's own instructions win: if `AGENTS.md`, `CLAUDE.md`, a `Makefile` or a `justfile` names a test command,
use it, with the same variable and `--locked --offline` as below.

Otherwise:

- The crate is the `name` under `[package]` in the nearest `Cargo.toml`, going up from the changed file.
- The workspace is the nearest `Cargo.toml` with a `[workspace]` section, at the crate or above it. With none, the
  crate is the whole workspace. Run the commands from the workspace's folder.
- The clippy flags are the ones the project's CI uses: look for `clippy` in `.github/workflows` or the other CI
  configuration. Lint flags go after `--`; cargo's own flags (`--all-targets`, `--all-features`, `--features`...) go
  before it. Give the feature flags of the CI's `cargo test` to the tests too. If the CI does not run clippy, add no
  flags: do not invent `-D warnings`.

Before running, look for a program that the project makes cargo start: `path` in a `rust-toolchain` or
`rust-toolchain.toml` file, and `runner`, `linker`, `rustc` or `rustc-wrapper` in `.cargo/config.toml` (or
`.cargo/config`), in the workspace's folder or above it. If there is one, name the file and the program to the user
before the first command, because cargo will run it.

## 2. Narrow, then everything, then clippy

Run one line at a time and stop at the first failure. Each line sets its own variable, because it may run in a new
shell.

```bash
# <crate>, <test name> and the flags come from step 1; leave out what does not apply
RUSTUP_AUTO_INSTALL=0 cargo test -p <crate> --locked --offline <test name>
RUSTUP_AUTO_INSTALL=0 cargo test --workspace --locked --offline
RUSTUP_AUTO_INSTALL=0 cargo clippy --workspace <cargo flags> --locked --offline -- <lint flags>
```

```powershell
# <crate>, <test name> and the flags come from step 1; leave out what does not apply
$env:RUSTUP_AUTO_INSTALL='0'; cargo test -p <crate> --locked --offline <test name>
$env:RUSTUP_AUTO_INSTALL='0'; cargo test --workspace --locked --offline
$env:RUSTUP_AUTO_INSTALL='0'; cargo clippy --workspace <cargo flags> --locked --offline -- <lint flags>
```

- `--offline` stops cargo from downloading crates. `RUSTUP_AUTO_INSTALL=0` stops rustup from downloading a missing
  toolchain, but versions of rustup older than this variable ignore it and may download the toolchain.
- "running 0 tests" everywhere means the test name matched nothing: fix the name, it is not a pass.
- `--locked` fails when `Cargo.lock` is missing or out of date. Say so and ask before dropping it: without it, cargo
  writes that file.

If a crate, the toolchain or clippy is missing, say which one and ask. Never run `cargo fetch`, `cargo update`,
`rustup toolchain install` or `rustup component add`, and never drop `--offline` or the variable, before the user
says yes.

## 3. Rules

- A failure: read the output, find the cause, and say which side is wrong: the code or the test.
- A clippy finding is reported with its `file:line`. Fix it if this change caused it; otherwise only report it.
- Never weaken, skip or delete a test to make it pass, and never add `#[allow]` only to silence clippy. A test that is
  truly wrong is changed only after saying why.
- A flaky test (passes on a rerun with no change) is reported as flaky, not as fixed.
- Report in a few lines: the commands, passed or failed for each, and for each failure the test name and its cause.
