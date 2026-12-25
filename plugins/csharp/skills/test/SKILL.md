---
name: test
description: Runs the .NET tests related to a C# change, the narrowest relevant test first, then the whole solution, without restoring packages, checks that tests really ran, and reports failures briefly with their cause. Use when C# code changed and needs checking, before a commit or a pull request, when the user asks to run the .NET tests, or when the user runs /csharp:test.
argument-hint: "[test class, project or filter; empty for the tests related to the change]"
allowed-tools: Read, Grep, Glob
---

# Run the .NET tests

Input: `$ARGUMENTS`. If empty, start from the tests related to what changed in this conversation (or in `git diff`).

## 1. Find the test project and the solution

The project's own instructions win: if `AGENTS.md`, `CLAUDE.md` or a `Makefile` target names a test command, use it,
also without restoring (section 3).

Otherwise:

- **Test project**: the nearest test `*.csproj` with a `ProjectReference` to the project that changed.
- **Solution**: the `*.sln` or `*.slnx` that contains it. Always name its path: with more than one in a folder,
  MSBuild fails with MSB1011. If there is no solution, use the test project in its place.

Then check what was restored: the related test project before the narrow run, and **every test project** of the
solution before the solution run. `--no-restore` says nothing about a project that was never restored, and still exits
0. A restored one has `obj/project.assets.json` next to its `.csproj`. With `UseArtifactsOutput`, it is
`artifacts/obj/<Project>/project.assets.json`, next to the `Directory.Build.props` that sets it. If one is missing, go
to section 3.

## 2. Narrow, then everything

Run one line at a time and stop at the first failure. Each line sets its own variable, because it may run in a new
shell.

```bash
DOTNET_CLI_TELEMETRY_OPTOUT=1 dotnet test "<test project>" --no-restore --filter "FullyQualifiedName~<TestClass>"
DOTNET_CLI_TELEMETRY_OPTOUT=1 dotnet test "<solution>" --no-restore
```

```powershell
$env:DOTNET_CLI_TELEMETRY_OPTOUT='1'; dotnet test "<test project>" --no-restore --filter "FullyQualifiedName~<TestClass>"
$env:DOTNET_CLI_TELEMETRY_OPTOUT='1'; dotnet test "<solution>" --no-restore
```

- The exit code is not enough: a pass needs one summary line, with a passed count above zero, for each test project in
  the run. A project without a line did not run.
- "No test matches the given testcase filter" also exits 0: fix the filter, it is not a pass.
- With `"test": {"runner": "Microsoft.Testing.Platform"}` in `global.json`, `dotnet test` takes `--solution` or
  `--project` instead of a bare path, and `--filter` depends on the test framework: check that project's docs.

## 3. Packages missing

If packages are missing or the assets file is out of date, say so and ask before running `dotnet restore`. Never run
`dotnet restore`, `dotnet tool restore` or `dotnet add package`, and never drop `--no-restore`, before the user says
yes.

## 4. Rules

- A failure: read the output, find the cause, and say which side is wrong: the code or the test.
- Never weaken, skip or delete a test to make it pass. A test that is truly wrong is changed only after saying why.
- A flaky test (passes on a rerun with no change) is reported as flaky, not as fixed.
- Report in a few lines: the commands, the passed and failed counts of each, and for each failure the test name and
  its cause.
