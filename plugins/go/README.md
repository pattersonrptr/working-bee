# go

The Go hat. Every Go file Claude edits comes out formatted by gofmt, and a syntax error goes straight back to
Claude, next to the edit that caused it.

## Install

```
/plugin install go@working-bee
```

It depends on `core`, which is installed with it.

## What it does

| Part | What it does |
|---|---|
| Hook (after `Edit`/`Write`) | Formats the `.go` file just changed with `gofmt` and keeps its line endings. A syntax error is shown to Claude with its line (up to 20 lines) and the file is left as it is. Files in a `vendor` or `testdata` folder, or outside the project, are left alone. |
| `/go:test [target]` | Finds the module of the change (the nearest `go.mod`), then runs the narrow test, `go vet ./...` and `go test ./...`. Never downloads a module or a toolchain without asking, and never weakens a test to make it pass. |

If gofmt is not installed, Claude is told once per session and nothing else happens. The hook itself never installs
anything and makes no network calls (a version manager might: see [Limits](#limits)).

## What runs without asking you

After each edit, without a permission prompt, the hook runs one program: `gofmt`, with no arguments and the file on
stdin. It is the first `gofmt` on your PATH that is outside the project. gofmt has no project configuration, and a
`gofmt` inside the project is never run. With a plain Go installation, a repository can change only the two settings
below; with a version manager it may also influence which gofmt version runs (see [Limits](#limits)).

`/go:test` is different: it runs the project's tests. A project's own code, tools and configs are code, so every
command goes through the normal permission prompt.

## Settings

Per project, in `.claude/working-bee.json`:

```json
{
  "go": {
    "format": true,
    "report": true
  }
}
```

`format: false` leaves your files alone, but syntax errors still go to Claude. `report: false` formats and tells
Claude nothing, not even that gofmt is missing.

To turn the hook off, set both to `false`: nothing runs. To turn off the skill too, disable the plugin
(`/plugin disable go@working-bee`).

## Limits

- gofmt reads the file from stdin, where Go also accepts a piece of a file. A missing `package` line is not reported
  by the hook; `/go:test` finds it.
- If the `gofmt` on your PATH is a version manager's shim (asdf, mise, goenv), the shim picks the version. It may read
  the project's version file and, depending on its settings, install a missing version. We have not tested shims.
- A file with mixed line endings comes out with the ones most of its lines had.
