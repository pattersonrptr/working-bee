---
name: test
description: Runs the project's JavaScript or TypeScript tests with its own package manager (npm, pnpm, yarn or bun), the narrowest relevant tests first and then the whole suite, then checks the types, and reports failures briefly with their cause. Use when JavaScript or TypeScript code changed and needs checking, before a commit or a pull request, when the user asks to run the tests, or when the user runs /test.
argument-hint: "[test file or pattern; empty for the tests related to the change]"
allowed-tools: Read, Grep, Glob
---

# Run the JavaScript and TypeScript tests

Input: `$ARGUMENTS`. If empty, start from the tests related to what changed in this conversation (or in `git diff`).

## 1. Find the package manager

The project's own instructions win: if `AGENTS.md`, `CLAUDE.md` or a `Makefile` names a test command, use it.
Otherwise read `packageManager` in the nearest `package.json`, from the changed file up to the repository root. If
no `package.json` has it, the lock file decides:

| Found | Package manager | Test command |
|---|---|---|
| `package-lock.json`, `npm-shrinkwrap.json` | npm | `npm test -- <args>` |
| `pnpm-lock.yaml` | pnpm | `pnpm test <args>` |
| `yarn.lock` | yarn | `yarn test <args>` |
| `bun.lock`, `bun.lockb` | bun | `bun run test <args>` |

- Lock files of more than one package manager and no `packageManager`: ask which one to use.
- `bun test` starts Bun's own test runner. Use it only when the project's `test` script does.

**Never download anything without asking.** No `node_modules`: ask before installing. Never use `npx`, `pnpm dlx`,
`yarn dlx` or `bunx`. pnpm and yarn can also download by themselves: before the first command with either, read
[references/package-managers.md](references/package-managers.md) and set the variables it lists
(`COREPACK_ENABLE_NETWORK=0` and, for pnpm, three more).

## 2. Narrow, then wide

Read the `test` script in `package.json` first: it says which runner it starts and with which options.

1. Run the tests closest to the change:

   | Runner | Arguments |
   |---|---|
   | Vitest | `related --run <changed file>` if the script is only `vitest`; otherwise a test path with `--run` |
   | Jest | `--findRelatedTests <changed file>`, or a test path |
   | Node's own runner | a test file |

2. If they pass, run the whole suite.
3. A failure: read the output, find the cause, and say which side is wrong: the code or the test.

Never start watch mode, it does not end. Vitest: `run` or `--run`. Jest: no `--watch`, and add `--watchAll=false`
when the script turns it on.

## 3. Check the types

1. If `package.json` has a script for it (`typecheck`, `type-check`, `check-types`, `tsc`), run that.
2. Otherwise, with a `tsconfig.json` and TypeScript installed: `node node_modules/typescript/bin/tsc --noEmit`.
3. If that `tsconfig.json` has `"files": []` and `references`, `tsc --noEmit` checks nothing and still exits 0.
   Use `node node_modules/typescript/bin/tsc -b --noEmit`. It can write `.tsbuildinfo` files: do not commit them.
4. No `tsconfig.json`: skip this step.

## 4. Rules

- Never weaken, skip or delete a test to make it pass. A test that is truly wrong is changed only after saying why.
- A flaky test (passes on a rerun with no change) is reported as flaky, not as fixed.
- Report in a few lines: commands, passed/failed counts, type errors, and for each failure the test name and its
  cause.
