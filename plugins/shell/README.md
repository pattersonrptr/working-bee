# shell

The shell hat. shellcheck reads every `.sh` and `.bash` file Claude edits, and what it finds goes straight
back to Claude, next to the edit that caused it. Where the project uses shfmt, the file comes out formatted
too.

## Install

```
/plugin install shell@working-bee
```

It depends on `core`, which is installed with it. `shellcheck` and `shfmt` are yours to install: the hook
never installs or downloads anything.

## What it does

After each `Edit` or `Write` of a script inside the project, these run without a permission prompt:

| Tool | When | Command |
|---|---|---|
| shfmt | only where the project declares it | `shfmt -w --apply-ignore ./<file>` |
| shellcheck | unless `report` is `false` | `shellcheck --format=gcc --severity=warning --exclude=SC1008,SC2187 ./<file>` |

- **Declared** means that an `.editorconfig`, from the file's folder up to the project root, has a key only
  shfmt reads (`switch_case_indent`, `binary_next_line`, `space_redirects`...), or that `format` is `true` in
  the settings below. `indent_style` alone does not count. The key counts in any section, even one that does not
  match the script: shfmt then formats that script with its defaults (tabs).
- shfmt gets no formatting flag, because any of them makes it ignore `.editorconfig`. A script that
  `.editorconfig` marks with `ignore = true` is left as it is.
- shellcheck's findings are shown to Claude (up to 20 lines). shellcheck never changes the file.
- Scripts for other shells (a zsh or fish shebang, for example) and files outside the project are left alone.
- A missing tool is mentioned once per session (shfmt only where it is declared). A tool that fails or takes
  too long gives Claude a note, not a problem to fix.

## What it trusts

- The tools read the project's own `.shellcheckrc` and `.editorconfig`. Treat those files like code: review
  them before you work in a repository you do not know.
- Tools are looked up on PATH, and one that lives inside the project is never run. On Windows only `.exe`
  files count, not `.cmd` or `.bat` shims.

## Good to know

- A shfmt too old to know `--apply-ignore` formats nothing, and Claude gets a note. Update it, or turn formatting
  off with `format: false`.
- A `.sh` script with no shebang gets SC2148. Add a shebang, a `# shellcheck shell=bash` line, or `shell=bash` in
  `.shellcheckrc`.
- SC1008 and SC2187 are left out: they only say that shellcheck does not fully know the shell in the shebang
  (mksh, ash), and that shebang is right.
- There is no severity setting here: silence a check with `disable=SC2034` in `.shellcheckrc`.

## Settings

Per project, in `.claude/working-bee.json`:

```json
{
  "shell": {
    "format": true,
    "report": true
  }
}
```

`format: true` always runs shfmt, `false` never does, and without it `.editorconfig` decides. `report: false`
hands nothing back to Claude and does not start shellcheck.

To turn it off in one project, use `{"shell": {"format": false, "report": false}}`: then nothing runs. To turn
it off everywhere, run `claude plugin disable shell@working-bee`.
