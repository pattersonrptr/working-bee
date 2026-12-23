# Contributing

Bug reports, ideas and pull requests are welcome. English or Portuguese, whichever you prefer; what goes into the
repository is in English (except `README.pt-BR.md`). One person maintains this project, so answers may take a few
days.

## Report a bug or suggest something

Open an [issue](https://github.com/pattersonrptr/working-bee/issues). For a bug, say:

- the plugin and its version (`claude plugin list`), your Claude Code version and your operating system;
- what you did, what you expected and what happened;
- for a guard: the exact command or file it blocked, or let through.

Remove tokens, names and private paths before you paste anything. If you found a way around a guard, an issue is
fine: the guards catch honest mistakes, they are not a security boundary.

## Before a big change

Open an issue first when you want to add a plugin, a dependency or a network call, or to make a guard block or ask
less. Small fixes can go straight to a pull request.

## Set up

You need Git, Python 3.10 or newer, and Claude Code.

```
git clone https://github.com/pattersonrptr/working-bee
cd working-bee
python -m pip install pytest ruff
git config core.hooksPath .githooks      # privacy check before every commit
```

To try a change in a real session without installing it, start Claude Code with the plugin's folder:

```
claude --plugin-dir plugins/core
```

## Make the change

1. Work on a branch; `main` only takes pull requests.
2. Follow [AGENTS.md](AGENTS.md). It is written for coding agents, but the rules are the same for people. The ones
   that come up most:
   - hooks use only the Python standard library, and let the call through when they fail unexpectedly;
   - every hook rule has a test that **must block** and one that **must pass**;
   - when a plugin's behavior changes, bump the `version` in its `plugin.json` and in both READMEs.
3. If you changed a skill, an agent, a hook's docstring or a manifest, run `python -I tools/build_help_catalog.py`.
4. Run what CI runs:

   ```
   python -m pytest -q
   python -I tools/privacy_check.py --all
   claude plugin validate . --strict
   claude plugin validate plugins/<name> --strict
   ```

5. Open the pull request saying what changed, why, and how you tested it. CI runs on Linux, macOS and Windows.

Evals are not part of CI, because each run spends the credential of whoever runs it. You do not need to run them;
if you do, put the numbers in the pull request, including the bad ones.

## Using AI

This project is built with Claude Code, and AI-written contributions are fine. Read what you send, run it, and be
ready to explain every line.

## License

Contributions are released under the [MIT license](LICENSE). If you include code or text written by someone else,
its license must allow it, and the pull request must credit the source.
