# Gotchas

Surprises that cost time. Each one: what happens, why, what to do. The date says when it was last verified.

## Hooks

- **`python3` on Windows can be the Microsoft Store stub** (verified 2026-11-24). It prints "Python was not found"
  and exits 49. Claude Code treats any exit other than 0 or 2 as a non-blocking error, so the call goes through
  and **the guard is silently off**. Fix: `plugins/core/hooks/run.sh` probes `python3`, `python` and `py -3` for
  a real Python 3.10+ and caches the winner in `$CLAUDE_PLUGIN_DATA`.
- **A fail-open hook that crashes looks exactly like one that allowed the call** (2026-11-24). Tests of "this must
  pass" would pass vacuously. Fix: `WORKING_BEE_DEBUG=1` makes hooks re-raise; the test suite always sets it.
- **Hooks read the event from stdin, not from environment variables** (2026-11-24). Scripts that read invented
  variables (such as `CLAUDE_TOOL_NAME`) never fire and look fine. `/core:audit-settings` checks for this.
- **`python -I` removes the script's own folder from `sys.path`** (2026-11-24). Isolated mode is worth it (no
  `PYTHONPATH` surprises), so each hook inserts its own folder before importing `_common`.
- **Probing for Python on every call costs ~250 ms on Windows** (2026-11-24). PreToolUse hooks run before every
  matching tool call; the launcher cache brings a call down to ~190 ms.
- **`${CLAUDE_PLUGIN_ROOT}` arrives with backslashes on Windows** (2026-11-24): `C:\...\plugins\core/hooks/run.sh`.
  Git Bash accepts it as long as it is quoted.
- **`${user_config.KEY}` is an error inside a shell-form hook command** (docs, 2026-11-24). Read the environment
  variable `CLAUDE_PLUGIN_OPTION_KEY` instead.
- **On Windows, a hook that reads text from `sys.stdin` can switch itself off** (verified 2026-12-24, with stdin in
  cp1252 on Linux). The event is UTF-8, but Python opens a pipe in the system's encoding. A curly quote then raises
  an error, the hook fails open, and the guard is silently off; an accent in a path turns into other characters and
  the file is not found. Fix: `json.loads(sys.stdin.buffer.read())`. `tests/test_stdin_encoding.py` runs every
  registered hook that way.
- **Hook environment variables do not exist in the Bash tool** (docs, 2026-11-24). `CLAUDE_PLUGIN_ROOT` and friends
  are set for hook processes only.
- **The Grep tool with no `path` searches the whole project** (2026-11-24). `guard_files` only sees the path
  argument. ripgrep skips git-ignored files by default, so keep `.env` in `.gitignore`.

- **`guard_commands` reads heredoc text as commands** (verified 2026-12-23). Writing a file through a shell heredoc
  is blocked on `main` when a line of the text looks like a commit or a push. Kept on purpose: `bash <<EOF` does
  run that text, so skipping it would open a hole. Create such files with the Write tool.
- **A formatter in PostToolUse does not break Claude's next Edit** (verified 2026-11-24). Claude Code notices the
  file changed after the edit and tells Claude so ("likely a formatter... Read the file first" if the next
  `old_string` targets a reformatted region). No workaround needed.
- **A `PreToolUse` hook on Bash sees the state before the whole command** (verified 2026-12-25). In
  `git add x && git commit`, nothing is staged yet when the hook runs, so a check of `git diff --cached` finds
  nothing. Read what the command is about to stage as well, as `guard_terms.py` does.

## Plugins and marketplaces

- **An installed plugin cannot reach another plugin's files** (2026-11-24). `${CLAUDE_PLUGIN_ROOT}` is per plugin,
  in its own cache folder, so a dependency's `run.sh` is out of reach. Each plugin with hooks ships a copy of
  core's launcher; `tests/test_manifests.py` fails if a copy drifts.

- **Plugin agents ignore `permissionMode`, `hooks`, `mcpServers` and `initialPrompt`** (docs, 2026-11-24), for
  security. An agent that sets them only looks restricted. Limit it with `tools`. `tests/test_manifests.py` fails
  if a plugin agent uses those fields.
- **`isolation: worktree` branches from the default branch, not from the session's `HEAD`** (docs, 2026-11-24).
  An isolated agent does not see the current branch's commits unless the prompt tells it to check them out.
- **`hooks/hooks.json` must wrap the events in a top-level `"hooks"` key** (docs, 2026-11-24); an inline `hooks`
  object in `plugin.json` must not. `tests/test_manifests.py` checks the file.
- **Plugin options (`userConfig`) are stored in the user's settings** (docs, 2026-11-24), so they cannot vary by
  project. Per-project rules live in `.claude/working-bee.json` ([ADR 0003](decisions/0003-project-settings-file.md)).
- **`claude plugin install` reports options "not yet set" even when they have defaults** (2026-11-24). The hooks
  keep their own defaults, so an unset option never changes behavior.
- **`claude plugin validate --strict` fails without a `version`** (2026-11-24). See
  [ADR 0001](decisions/0001-versioning.md).
- **`enabledPlugins` in a project's settings is not an installation** (2026-11-24). Each machine still runs
  `claude plugin install core@working-bee --scope project` once (which also rewrites the key order of
  `.claude/settings.json`: restore it with git if you care about the diff). A plugin that works may just be riding
  on an install made somewhere else.
- **A local-path marketplace ignores the version pin** (docs, 2026-11-24): edits apply on the next session or
  `/reload-plugins`, which is what you want while developing.

- **Adding the marketplace from GitHub fails when user settings already list it from a folder** (2026-12-08):
  "Cannot add marketplace "working-bee": its source doesn't match its extraKnownMarketplaces entry". The author's
  own machine registers `working-bee` as a `directory` source for development. To try the install as a stranger,
  start a clean configuration: `CLAUDE_CONFIG_DIR=/tmp/wb-stranger claude`.

- **`claude plugin details` counts hooks as free** (CLI 2.1.341, 2026-12-09). It labels hooks "harness-only, no
  model context cost", but text a hook returns (a `SessionStart` brief, `additionalContext`) does enter the
  session. Measure it by running the hook with event JSON, as the README's token table was.

## Evals

- **A plugin with a dependency silently drops out of its own eval** (CLI 2.1.340, 2026-12-08). A case loads only
  the plugin under test; `dev-workflow` needs `core`, so the run's init says `dependency-unsatisfied` and the
  "with" arm runs **without** the plugin, scoring like the baseline. The report does not warn. Fix: list both in
  the case (`plugins: ["../..", "../../../core"]`) and run from the repository root with `--eval-dir
  plugins/<name>/evals`; from inside the plugin, `../../../core` is outside what a case may load. A `tool_used`
  grader on the skill shows whether the plugin really ran.
- **git cannot run inside an eval** (Linux, CLI 2.1.340, 2026-12-08). Any Bash call to `git` fails with
  "/usr/bin/git: Permission denied" (exit 126) even when granted with `--allow-tools`; `python3` runs. Not in the
  docs. Fix: the scaffold script (which runs outside the sandbox) can use git, then leave plain files, such as a
  patch file for `/review`.
- **Whether a skill fires depends on the session model** (2026-12-09). The same prompt started `/review` 6 of 6
  times on Opus 5.5 and 0 of 6 on Sonnet 5.5. A `tool_used: Skill` grader catches it; without one, a "with" arm
  can quietly measure the bare model.
- **`--keep-temp` is the only way to see a run's transcript** (2026-12-08): `<kept dir>/out/trace.jsonl`. Its
  first `system/init` line lists the loaded plugins, skills and `plugin_errors`.
- **An `llm` grader with no `focus` sees only the last message** (CLI 2.1.341, 2026-12-09). A run that edited the
  file well but did not describe it in its reply fails; a run that only proposed the change can pass. This
  inflated a with/without gap. Fix: grade the file (`focus: {source: file, path: ...}`), and when the skill asks
  before writing, authorize the write in the prompt so both arms leave a file to grade.
- **A `regex` grader can read a file, and `^` needs the `m` flag** (CLI 2.1.341, 2026-12-09). Not in the docs;
  verified with a probe case: `target: {source: file, path: docs/gotchas.md}` works, also on a file the scaffold
  created; `match` takes `contains`, `not_contains` or `count:N`; `flags` takes JavaScript flags (`m`, `i`). The
  default judge (`haiku`) misgraded counts ("exactly one entry"), so anything countable belongs in a `regex`.

## Permissions

- **`Write(path)` deny rules are ignored** (Claude Code warning, 2026-11-24): file permission checks only match
  `Edit(path)`, which covers every file-editing tool. `Read(path)` is separate. `/core:audit-settings` flags it.
- **`claude -p` in a folder never opened interactively ignores the project's `permissions.allow`** (verified
  2026-11-24). It prints "Ignoring 3 permissions.allow entries from .claude/settings.json: this workspace has not
  been trusted." Allow rules only apply after the trust dialog is accepted once interactively (or
  `hasTrustDialogAccepted` is set in `~/.claude.json`). Plugins and hooks still load, so only the permissions
  differ. Fix: open the folder once with `claude` and accept the dialog before testing non-interactively.

## Orchestration

- **`claude --bg` in a folder never opened interactively fails** (verified 2026-12-06): "Workspace not trusted. Run
  `claude` in <folder> once and accept the trust prompt, then retry." A fresh clone needs one interactive
  `claude` before `/deliver` can start sessions there.
- **A background session gets its worktree only before its first file edit** (verified 2026-12-06). Until then its
  commands run in the main checkout, on your branch: a `git switch` there moves your checkout. `claude --bg -w
  <name>` creates the worktree up front.
- **`claude rm` removes a session's worktree but keeps its branches** (verified 2026-12-06), both
  `worktree-<name>` and any branch the session created. It refuses while the worktree has uncommitted changes.
- **`.claude/worktrees/` shows up as untracked** unless it is in `.gitignore` (2026-12-06).
- **A worktree starts without dependencies or local files** (2026-12-06): no `node_modules`, no `.venv`, no `.env`.
  Each background session installs them before its tests, and anything that reads `.env` (test accounts, keys)
  has nothing there. Budget the time, and keep secrets out of the session's reach on purpose.
- **Two sessions that start the Docker stack fight over the same ports** (2026-12-06). Each worktree is its own
  checkout, but the compose file maps the same host ports. Run one slice's end-to-end check at a time.
- **Containers that bind-mount a worktree leave root-owned files in it** (2026-12-06): logs and `__pycache__`
  written by a container running as root. `claude rm` then fails with a permission error. Remove them with the
  same image: `docker run --rm -v "$PWD/.claude/worktrees:/w" --entrypoint rm <image> -rf /w/<name>`.
- **`docker compose up -d` from the main checkout starts every service** (2026-12-06), including ones the session
  never started (in Garimpei: the scraper and its scheduler, which would collect from the stores). Restart only the
  services that were running: `docker compose up -d <service> ...`.
- **Agent teams came without the shared task list** (verified 2026-12-06, CLI 2.1.337, with
  `CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS=1`). The lead started named background agents that talk through
  `SendMessage`, but neither the lead nor the teammates had `TaskCreate`, `TaskUpdate` or `TaskList`, which the
  docs describe as the team's core. Check which tools the lead really has before designing around the docs.
- **Teammates cannot wait for each other** (2026-12-06). They end their turn early; a new message wakes them from
  their history. Expect several partial reports per teammate, some saying "no reply yet" while the reply sits in
  the queue.
- **A workflow cannot wait for the user** (docs, 2026-12-06): "no mid-run user input". Anything with an approval
  step in the middle, such as `/slice`, has to run in a session.
- **Worktrees branch from the remote's default branch, not from your `HEAD`** (docs, 2026-12-06), for `claude -w`,
  background sessions and `isolation: worktree` alike. Unpushed commits on your branch are not there.
- **`claude rm` cannot remove a `blocked` session while the background service is off** (verified 2026-12-25, 2.1.358,
  Linux). It says "the background service may be restarting. Try again in a moment", but trying again did not help;
  `claude stop` fails the same way. Finished sessions are removed fine. Fix: keep `claude daemon run` open in another
  terminal while running `claude rm`.

## Skills

- **A skill that interviews the user cannot do so in `claude -p`** (2026-11-24). For headless tests, put the answers
  in the prompt and say the user pre-approves the writes. That is what `/memory:agents-md init` was tested with.
- **In `claude -p --permission-mode acceptEdits`, writes to `.claude/settings.json`, `.claude/working-bee.json` and
  `.githooks/` were held for approval** (2026-11-24), with no working-bee guard loaded; other files were written.
  Probably Claude Code's own protection of config and hook paths (a guess). Headless tests of `/bootstrap` check
  the content the skill prints for those files instead.
- **The transcript view (Ctrl+O) hides a skill's question** (2026-11-24). During `/bootstrap` the session looked
  stuck after the first step; the AskUserQuestion dialog was under the detailed transcript. Press Ctrl+O again to
  see it. Worth a line in any skill README that asks questions.
- **Claude Code treats `.git/` as a sensitive path** (2026-11-24). In a headless `/slice` run, writing evidence
  to `.git/slice/` was refused. `/slice` now keeps red and green in commit messages instead. Interactive
  sessions ask first, which is why `/bootstrap` asks before it creates `.git/info/sensitive-terms`.
- **A checklist that names a mechanism will be applied too widely** (2026-11-24). The audit suggested `ask_paths`
  (file paths) to guard a deploy command. Say exactly what each guard covers in the reference files.

## JavaScript tools

- **Prettier waits on stdin for ever when an option swallows the file name** (verified 2026-12-24). With no file
  left on the command line it reads the code from stdin, and a hook that leaves stdin open hangs until its
  timeout. Fix: start every tool with `stdin=subprocess.DEVNULL`.
- **`--ignore-path` replaces Prettier's default ignore files** (verified 2026-12-24). Prettier 3 reads `.gitignore`
  and `.prettierignore` from the current folder; pass the flag once and neither is read unless it is named too.
  Prettier 2 keeps only the last `--ignore-path`. Fix: pass every ignore file, the nearest `.prettierignore` last.
- **`tsc --noEmit` checks nothing in a solution-style project** (verified 2026-12-24, TypeScript 6.0). With
  `"files": []` and `references` in `tsconfig.json` it exits 0 whatever the errors. Fix: `tsc -b --noEmit`, which
  writes `.tsbuildinfo` files.
- **`COREPACK_ENABLE_NETWORK=0` does not stop pnpm from downloading** (docs, 2026-12-24). pnpm fetches the version
  the project declares by itself (`pmOnFail`, default `download`) and installs before `pnpm run` or `pnpm test`
  when `node_modules` is stale (`verifyDepsBeforeRun`, default `install`). Fix: also set
  `pnpm_config_pm_on_fail=error` and `pnpm_config_verify_deps_before_run=false`, and for pnpm 10
  `npm_config_manage_package_manager_versions=false`.

## Python and uv

- **`uv run` installs before it runs** (verified 2026-12-25, uv 0.13.13). A bare `uv run pytest` downloads missing
  packages and rewrites a stale `uv.lock`, without a question. `--no-sync` stops that, with two holes when there is no `.venv`:
  it still downloads a Python if none fits (`--no-python-downloads` stops it), and `pytest` can come from `PATH`,
  outside the project, and pass (`python -m pytest` fails instead). Hence
  `uv run --no-sync --no-python-downloads python -m pytest`.
- **`poetry run pytest` can run a pytest from outside the project** (verified 2026-12-25, Poetry 2.5.1). With no
  environment it creates an empty one without a question, does not find `pytest` there and takes the one on `PATH`.
  `poetry run python -m pytest` creates the environment too, but then fails with "No module named pytest".
  `poetry env info --path` says whether there is one and creates nothing.

## CI

- **GitHub's `ubuntu-latest` (Ubuntu 26.04) has no Python 3.9** (2026-11-24): `setup-python` fails in seconds with
  "version '3.9' ... was not found". 3.9 is past end of life; the minimum is now 3.10.
- **On a private repository, macOS runners use minutes 10x and Windows 2x.** The full matrix costs about 15 billed
  minutes per run; drop macOS from pull requests if the free quota gets tight.

## Go

- **`GOPROXY=off` alone does not stop every download** (verified 2026-12-24, Go 1.27.4). Modules that match
  `GOPRIVATE` or `GONOPROXY` skip the proxy setting and are fetched directly from their repository. Add
  `GONOPROXY=none`, as `/go:test` does.
- **gofmt exits 2 for more than syntax errors** (verified 2026-12-24, Go 1.27.4). A panic and a rejected option exit 2
  as well; only a position on stderr tells a syntax error apart, and a `//line` directive changes the name in it.
  From stdin gofmt also accepts a fragment (no `package` line) and keeps the CRLF around it. The hook in
  `plugins/go` handles both; `/go:test` finds the missing line.

## Rust

- **rustfmt turns CRLF into LF** (verified 2026-12-24, rustfmt 1.11.0), both on stdin and in place, so on a CRLF file
  every line changes. The hook in `plugins/rust` puts the CRLF back when most lines had it.
- **rustfmt exits 101 for an unterminated string, like a crash** (verified 2026-12-24, rustfmt 1.11.0). Other syntax
  errors exit 1. Only an `error` line with a position on stderr tells a syntax error from a panic.
- **rustfmt on stdin knows only the text it gets** (verified 2026-12-24, rustfmt 1.11.0). It does not see
  `#[rustfmt::skip]` on the `mod` line in the parent file, reports a fragment made for `include!()` as a syntax error
  ("expected item"), and drops a byte order mark. The hook in `plugins/rust` checks the direct parent, adds a hint to
  the error and puts the mark back.

## Java

- **`-o` and `--offline` do not stop a wrapper from downloading the build tool** (verified 2026-12-24, Maven Wrapper
  3.3.4, Gradle 9.9.4). They reach Maven or Gradle only after `mvnw` or `gradlew` has fetched it. `/java:test` looks
  under `~/.m2/wrapper/dists` or `~/.gradle/wrapper/dists` first. The folder there is named after a hash of the whole
  URL, so the same version from another URL is downloaded again. The older Maven wrapper (`distributionType=bin`) also
  downloads its own jar. `--offline` does stop Gradle's JDK download.
- **A wrong test name can end in `BUILD SUCCESS`** (verified 2026-12-24, Surefire 2.22.2 and 3.6.1). A narrow run
  with `-am` needs `-Dsurefire.failIfNoSpecifiedTests=false`, and that also hides a name that matches nothing. Look
  for a count above 0: a right class with a wrong method prints `Tests run: 0`.
- **PowerShell splits an unquoted `-Da.b=c` at the dot** (verified 2026-12-24, PowerShell 7.4.2 on Linux): Maven gets
  `-Da` and `.b=c`. Put single quotes around it.

## .NET

- **`dotnet test --no-restore` on a project that was never restored prints nothing and exits 0** (verified
  2026-12-24, .NET SDK 10.0.405, the xunit template). `dotnet build --no-restore` does fail, with NETSDK1004. A
  `--filter` that matches nothing exits 0 too. With one test project restored and one not, `dotnet test <solution>
  --no-restore` prints only the first one's "Passed!" and exits 0. Look for a count of passed tests from each test
  project, not at the exit code.
- **CSharpier exits 1 for everything** (verified 2026-12-24, 1.0.0 and 1.4.3): a syntax error, a crash, a bad option,
  a tool that is not restored. Only the text tells them apart, and the sentence changed between versions. The hook in
  `plugins/csharp` looks for the file name and the `(line,col): error CS...` lines instead.
- **`dotnet csharpier` opens a network connection for telemetry** (verified 2026-12-24 with strace) unless
  `DOTNET_CLI_TELEMETRY_OPTOUT=1` is set; with it there is none.
- **CSharpier damages files that are not UTF-8** (verified 2026-12-24, 1.0.0 and 1.4.3, Linux). It reads Latin-1 or
  Windows-1252 as UTF-8, writes U+FFFD for each accent and exits 0. UTF-8 and UTF-16 with a byte order mark are kept.
  The hook leaves the other files alone.
- **Killing `dotnet` does not stop CSharpier** (verified 2026-12-24, 1.4.3, Linux). It runs as a child process, survives
  the timeout of `subprocess.run` and later overwrites newer edits. The hook kills the whole process group, and uses
  `taskkill /T` on Windows (that side was not run by hand).

## Windows and git

- **A CRLF in a shell script breaks bash** (`$'\r': command not found`). This machine has `core.autocrlf=true`;
  `.gitattributes` forces LF for every text file.
- **`subprocess.run(["bash", ...])` on Windows can start WSL's bash** (2026-11-24): Windows looks in System32
  before `PATH`. WSL cannot see `C:/` paths, so the call fails with "No such file or directory". Use the full path
  from `shutil.which("bash")`.
