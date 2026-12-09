---
name: help
description: Says what the working-bee plugins do, by task, which of them are on in this project, and what their hooks do on their own. With a plugin or skill name it explains that one in depth; with a question it answers from the catalog. Use when the user asks what working-bee or a plugin does, which command fits a task, why a hook blocked or asked, what is enabled here, or runs /core:help.
argument-hint: "[plugin | skill | question, or empty for the overview]"
allowed-tools: Read, Glob, Grep, Bash(printenv CLAUDE_CONFIG_DIR)
---

# working-bee help

Input: `$ARGUMENTS`.

Read [references/catalog.md](references/catalog.md) first: every plugin, skill, agent and hook, generated from the
plugins themselves. Answer only from it and from the files below; if something is not there, say so.

## What is on here

Read `enabledPlugins` in `.claude/settings.local.json`, `.claude/settings.json` and the user settings (the first
that names a plugin wins). The user settings are `$CLAUDE_CONFIG_DIR/settings.json` when that variable is set
(check with `printenv CLAUDE_CONFIG_DIR`), else `~/.claude/settings.json`. A plugin is on when its `<name>@working-bee` key is `true`. If none names
working-bee, say the plugins may still be on through another settings file, and show the install command:
`/plugin install <name>@working-bee`.

## Reply

- **Empty input:** the plugins that are on, then one table **by task** (a task in the user's words, the command
  that does it, one line on what happens), then **what runs on its own**: each hook of the plugins that are on, in
  one line. End with the plugins that are off, one line each, and `/core:help <name>` for details.
- **A plugin or skill name:** what it does, its arguments, what it needs (dependencies, `gh`, a runner), and for a
  plugin with hooks, what each hook blocks or asks, from [references/hooks.md](references/hooks.md).
- **A question** ("why was my push blocked?", "how do I plan a feature?"): the short answer, the command or hook
  behind it, and where to read more (the plugin's README in the working-bee repository).

Keep it short: the user wants to remember, not a manual. Use the user's language.
