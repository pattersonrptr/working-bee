# rust

The Rust hat. Every Rust file Claude edits comes out formatted by rustfmt, and a syntax error goes straight back to
Claude, next to the edit that caused it.

## Install

```
/plugin install rust@working-bee
```

It depends on `core`, which is installed with it.

## What it does

| Part | What it does |
|---|---|
| Hook (after `Edit`/`Write`) | Formats the `.rs` file just changed with `rustfmt`, and only that file: the modules it declares are not touched. Uses the edition in `Cargo.toml` (or in its workspace) and the project's `rustfmt.toml`, and keeps CRLF line endings and a byte order mark (BOM). A syntax error is shown to Claude with its line (up to 20 lines) and the file is left as it is. A module that its parent file declares with `#[rustfmt::skip]` is not formatted, as with `cargo fmt`, but its syntax errors are still shown. Files outside the project, or with no `Cargo.toml` between them and the project root, are left alone. |
| `/rust:test [target]` | Finds the crate and the workspace of the change, then runs the narrow test, the whole workspace and clippy with the flags your CI uses. Never downloads a crate or a toolchain without asking, and never weakens a test to make it pass. |

If rustfmt or its toolchain is not installed, or the edition cannot be read, Claude is told once per session and
nothing else happens. The hook itself never installs anything and makes no network calls (an old rustup might: see
[Limits](#limits)).

## What runs without asking you

After each edit, without a permission prompt, the hook runs one program: `rustfmt --edition <year>`, with the file on
stdin, from the file's folder. It is the first `rustfmt` on your PATH that is outside the project; one inside the
project is never run.

A project's own tools and configs are code. This is what a repository can change in that run:

- the formatting options in its `rustfmt.toml`;
- the toolchain, by its channel name in a `rust-toolchain` file, among the ones you have installed;
- the edition in its `Cargo.toml`;
- which modules are skipped, with `#[rustfmt::skip]`;
- the two settings below.

A `rust-toolchain` or `rust-toolchain.toml` file can also name a folder (`path`), and rustup would run the `rustfmt`
in it. When a file like that, in the file's folder or any folder above it, could do so, the hook does not start
rustfmt and tells Claude once per session.

`/rust:test` is different: it compiles the project and runs its tests and build scripts. Every command goes through
the normal permission prompt.

## Settings

Per project, in `.claude/working-bee.json`:

```json
{
  "rust": {
    "format": true,
    "report": true
  }
}
```

`format: false` leaves your files alone, but rustfmt still runs, so syntax errors still go to Claude. `report: false`
formats and tells Claude nothing, not even that rustfmt is missing.

To turn the hook off, set both to `false`: nothing runs. To turn off the skill too, disable the plugin
(`/plugin disable rust@working-bee`).

## Limits

- The hook and the skill set `RUSTUP_AUTO_INSTALL=0`, so rustup does not download a missing toolchain. Older versions
  of rustup may ignore it and download the toolchain that the project's `rust-toolchain` file names.
- With a toolchain file that uses `path`, Rust files are not formatted. The check is strict on purpose: a `/`, a `\` or
  a multi-line string anywhere in that file, outside lines that start with `#`, also stops it. So does a file over
  64 KiB. With a `Cargo.toml` over 1 MiB, the edition is not read and nothing is formatted.
- A file with mostly CRLF line endings keeps CRLF, even with `newline_style = "Unix"` in `rustfmt.toml`.
- For `#[rustfmt::skip]`, the hook looks only at the file that declares the module directly (up to 1 MiB). It does not
  see a skip further up or a module with `#[path]`. A skipped module declared inside a `mod name { ... }` block also
  stops the formatting of a module with the same name outside it.
- A file used only through `include!()` may hold a piece of code that is not a module, such as `[1, 2, 3]`. rustfmt
  calls that a syntax error. For "expected item" errors, the message tells Claude it may not be one.
- The hook does not run clippy, which has to compile the project. `/rust:test` does.
- rustfmt gets the content on stdin, so the `ignore` list of nightly's `rustfmt.toml` may not apply. We have not
  tested it.
