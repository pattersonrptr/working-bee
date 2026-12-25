# typescript

The TypeScript and JavaScript hat. Every file Claude edits comes out fixed and formatted by the project's own
ESLint, Prettier or Biome, and the errors they cannot fix go straight back to Claude, next to the edit that caused
them.

## Install

```
/plugin install typescript@working-bee
```

It depends on `core`, which is installed with it.

## What it does

| Part | What it does |
|---|---|
| Hook (after `Edit`/`Write`) | Runs the tools the project configures on the `.ts .tsx .js .jsx .mjs .cjs .mts .cts` file just changed, and only on it. Errors they could not fix are shown to Claude (up to 20 lines); warnings are not. Files outside the project or inside `node_modules` are left alone. |
| `/typescript:test [target]` | Runs the tests with the project's package manager (npm, pnpm, yarn or bun), the ones related to the change first and then the whole suite, never in watch mode. Then checks the types. Never weakens a test to make it pass. Each command goes through the normal permission prompt. |

## Which tools run

The hook looks for each tool's configuration from the file's folder up to the project root. The nearest one counts,
and the tool runs from its folder. No configuration: nothing runs and nothing is said.

| Configured | What runs |
|---|---|
| ESLint | `eslint --fix` |
| Prettier | `prettier --write`, after ESLint, with every `.gitignore` and `.prettierignore` from its folder up to the root |
| Biome | `biome check --write` |
| Biome and Prettier | the one with the nearer configuration; Biome when both are at the same level |
| Biome and ESLint | both, ESLint first; only Biome when its configuration is nearer |

The tool itself comes from the nearest `node_modules`, so one installed at the root of a monorepo works for every
package. The hook never downloads anything (no `npx`). A tool that is configured but not installed: Claude is told
once per session.

**These tools run after each edit without a permission prompt.** ESLint, Prettier and Biome, their plugins and their
configuration files belong to the project and are code: they run with your rights. That includes the ones Claude
itself writes or changes, so allowing edits also allows running them. Use this plugin only in repositories you
trust.

To be asked before Claude edits one of those configuration files, add them to `core`'s `ask_paths`, in the
project's `.claude/working-bee.json`:

```json
{
  "core": {
    "ask_paths": [
      "**/eslint.config.*",
      "**/.eslintrc*",
      "**/prettier.config.*",
      "**/.prettierrc*",
      "**/biome.json*",
      "**/.biome.json*"
    ]
  }
}
```

This covers Claude's edit tools. It does not cover a configuration inside `package.json`, a local plugin that the
configuration loads (add its path too), or a shell command that writes the file.

## Limits

- Yarn Plug'n'Play is not supported: there is no `node_modules` to find the tools in.
- A configuration above the project root does not count.
- With Prettier 2, only the nearest `.prettierignore` counts: it keeps one ignore file.
- With ESLint 8, a root `.eslintignore` is not read when the package has its own `.eslintrc`.
- With an `.eslintrc` that sets no TypeScript parser, ESLint cannot parse most `.ts` files: Claude gets a note, not
  an error to fix. With a parser, syntax errors go back like any other error.
- ESLint reports before Prettier formats, so its line numbers can be off when Prettier moves lines.

## Settings

Per project, in `.claude/working-bee.json`:

```json
{
  "typescript": {
    "fix": true,
    "format": true,
    "report": true
  }
}
```

`fix: false` stops the linter from changing the file, `format: false` stops the formatter, and `report: false` keeps
the remaining errors, and the notes about missing or failing tools, to yourself. With all three off, nothing runs.
To turn the hook off everywhere, disable the plugin: `/plugin disable typescript@working-bee`.
