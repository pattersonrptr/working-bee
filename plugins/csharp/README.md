# csharp

The C# hat. In a project that declares [CSharpier](https://csharpier.com/), every C# file Claude edits comes out
formatted, and a syntax error goes straight back to Claude, next to the edit that caused it.

## Install

```
/plugin install csharp@working-bee
```

It depends on `core`, which is installed with it.

## What it does

| Part | What it does |
|---|---|
| Hook (after `Edit`/`Write`) | Formats the `.cs` file just changed with the CSharpier declared in the project's .NET tool manifest (`.config/dotnet-tools.json` or `dotnet-tools.json`, in any folder from the file up to the project root). A syntax error is shown to Claude with its line (up to 20 lines). Not declared: nothing runs and nothing is said. |
| `/csharp:test [target]` | Finds the test project and the solution of the change, then runs the narrow test and the whole solution. Never restores a package without asking, does not take exit code 0 for a pass, and never weakens a test to make it pass. |

Claude is told once per session, and the file is left alone, when `dotnet` or a compatible SDK is missing, CSharpier is
not restored, the project declares a version other than 1.x, or the file is in an encoding CSharpier would damage. The
hook never restores or installs anything.

## What runs without asking you

After each edit, without a permission prompt, the hook runs `dotnet csharpier format` on that one file, with .NET's
telemetry off. `dotnet` is the first one on your PATH that is outside the project. If it takes more than 25 seconds, it
is stopped together with the CSharpier it started (on Windows, with `taskkill`).

A project's own tools and configs are code. The tool manifest picks the CSharpier version, among the ones you have
restored, and `global.json` picks the SDK, among the ones you have installed. Use this plugin only in repositories you
trust.

From .NET 10 on, `global.json` can also name the folder of an SDK (`paths`), even one inside the repository. When the
one `dotnet` would use could do so, the hook does not start `dotnet` and tells Claude once per session.

`/csharp:test` builds the project and runs its tests, which is also the project's code, so every command goes through
the normal permission prompt.

## Settings

Per project, in `.claude/working-bee.json`:

```json
{
  "csharp": {
    "format": true,
    "report": true
  }
}
```

`format: false` turns the hook off: nothing runs. `report: false` formats and tells Claude nothing, not even that
`dotnet` is missing. To turn off the skill too, disable the plugin (`/plugin disable csharp@working-bee`).

## Limits

- Only CSharpier 1.x.
- Only `.cs` files.
- With `paths` in `global.json`, C# files are not formatted. The check is strict on purpose: the word `"paths"`
  anywhere in that file, or a `\u` escape, stops it.
- Files that are not UTF-8 (or UTF-16 with a byte order mark) are left alone: CSharpier would damage their accents.
- A CSharpier installed globally is not used: the project did not choose it.
- `dotnet format` is not used, because it loads the whole workspace after each edit.
