---
name: test
description: Runs the Go tests of the module that changed, the narrowest relevant test first, then go vet, then the whole module, without downloading anything, and reports failures briefly with their cause. Use when Go code changed and needs checking, before a commit or a pull request, when the user asks to run the Go tests, or when the user runs /go:test.
argument-hint: "[package path or -run expression; empty for the tests related to the change]"
allowed-tools: Read, Grep, Glob
---

# Run the Go tests

Input: `$ARGUMENTS`. If empty, start from the tests related to what changed in this conversation (or in `git diff`).

## 1. Find the module

The project's own instructions win: if `AGENTS.md`, `CLAUDE.md` or a `Makefile` target names a test command, use it,
with the same three variables as below.

Otherwise, the module is the folder of the nearest `go.mod`, going up from the changed file and never past the
repository root. If the change touches several modules, run the commands for each one.

With a `go.work`, Go picks it up by itself, but `./...` still means one module: at a workspace root without a
`go.mod` it fails, so run from the module. If Go says the module is not listed in `go.work`, report it and ask: do
not edit `go.work` or set `GOWORK=off` on your own.

## 2. Narrow, then vet, then everything

Run one line at a time and stop at the first failure. Each line sets its own variables, because it may run in a
new shell.

```bash
# <module> is the folder with go.mod, <package> is relative to it
GOPROXY=off GONOPROXY=none GOTOOLCHAIN=local go -C <module> test -run '<TestName>' ./<package>
GOPROXY=off GONOPROXY=none GOTOOLCHAIN=local go -C <module> vet ./...
GOPROXY=off GONOPROXY=none GOTOOLCHAIN=local go -C <module> test ./...
```

```powershell
# <module> is the folder with go.mod, <package> is relative to it
$env:GOPROXY='off'; $env:GONOPROXY='none'; $env:GOTOOLCHAIN='local'; go -C <module> test -run '<TestName>' ./<package>
$env:GOPROXY='off'; $env:GONOPROXY='none'; $env:GOTOOLCHAIN='local'; go -C <module> vet ./...
$env:GOPROXY='off'; $env:GONOPROXY='none'; $env:GOTOOLCHAIN='local'; go -C <module> test ./...
```

- `-C` needs Go 1.20 or newer. On an older one, change to the module's folder first and leave `-C` out.
- `GOPROXY=off` and `GOTOOLCHAIN=local` stop Go from downloading modules or another toolchain. `GONOPROXY=none` is
  needed too: with `GOPRIVATE` set, Go fetches those modules directly even with `GOPROXY=off`.
- "no tests to run" means the `-run` expression matched nothing: fix the expression, it is not a pass.

If a module is missing, or `go.mod` needs a newer Go, say which one and ask. Never run `go get`, `go mod download`
or `go mod tidy`, and never drop the three variables, before the user says yes.

## 3. Rules

- A failure: read the output, find the cause, and say which side is wrong: the code or the test.
- A `go vet` finding is reported with its `file:line`. Fix it if this change caused it; otherwise only report it.
- Never weaken, skip or delete a test to make it pass. A test that is truly wrong is changed only after saying why.
- A flaky test (passes on a rerun with no change) is reported as flaky, not as fixed.
- Report in a few lines: the commands, passed or failed for each, and for each failure the test name and its cause.
