"""PreToolUse hook for shell commands: blocks risky git and shell commands, asks before ones that destroy work.

Runs on the Bash and PowerShell tools. Denies (exit 2, Claude reads why):

- ``git commit`` on a protected branch, and ``git push`` to one (explicit
  refspec, deletion, or a bare push from it);
- force pushes to a protected branch, and ``git push --mirror``;
- ``--no-verify`` (and ``git commit -n``), which skips the git hooks;
- ``gh pr merge --admin``, which bypasses branch protection;
- recursive deletes of a root, the home folder or the whole working directory;
- printing secret files (``cat .env``) and staging them (``git add .env``).

Asks the user: force pushes to other branches, ``git push --all``,
``git reset --hard`` and ``git clean -f``: legitimate, but they destroy work.

Branch protection on the git host is the real lock; this hook stops Claude
earlier, with a clear message. The command parsing is a heuristic: it reads
each segment of a chain (``&&``, ``||``, ``;``, ``|``, new lines) on its own,
follows ``cd`` between segments, and tracks the branch of each repository it
meets. A ``cd`` it cannot resolve (a variable, ``cd -``) is ignored.
Any unexpected error lets the call through (fail-open).
"""

from __future__ import annotations

import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _common as c  # noqa: E402

HOOK = "guard_commands"
SEGMENT_SPLIT = re.compile(r"&&|\|\||[;|\n]")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
PREFIXES = {"sudo", "command", "env", "time", "nohup", "&"}
GIT_OPTS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}

RM_COMMANDS = {"rm", "remove-item", "ri", "del", "erase", "rd", "rmdir"}
READERS = {
    "cat", "type", "head", "tail", "less", "more", "bat", "nl", "strings",
    "xxd", "od", "base64", "grep", "egrep", "rg", "findstr",
    "get-content", "gc", "select-string", "sls",
}  # fmt: skip
SEARCHERS = {"grep", "egrep", "rg", "findstr", "select-string", "sls"}  # first argument is a pattern
# options whose value is the next word (so it is not a file); -e/-f also mean the pattern is not positional
VALUE_OPTS = {  # grep and rg: case matters (-c counts, -C takes a number)
    "-e", "-f", "--regexp", "--file", "-m", "--max-count", "-A", "-B", "-C", "-g", "--glob",
    "-t", "--type", "-T", "--type-not",
}  # fmt: skip
PS_VALUE_OPTS = {"-pattern", "-path", "-literalpath", "-encoding"}  # Select-String: case-insensitive
PATTERN_OPTS = {"-e", "-f", "--regexp", "--file"}
FINDSTR_OPT = re.compile(r"^/[a-z](?::.*)?$", re.I)  # /s, /i, /c:"text"
DANGEROUS_TARGETS = {"/", "~", "$home", "${home}", "$env:userprofile", ".", "..", "*", ""}
DRIVE_ROOT = re.compile(r"^(?:[a-z]:|/[a-z])$")  # C: (Windows) or /c (Git Bash)

CD_COMMANDS = {"cd", "chdir", "set-location", "sl"}
UNRESOLVED = re.compile(r"[$`*?]")  # only the shell knows what these become
REDIRECT = re.compile(r"^(?:\d*|&|\*)[<>]")  # 2>/dev/null, &>log, > file
NEW_BRANCH = re.compile(r"^(?:-[a-zA-Z]*[cCbB]|--create|--force-create|--orphan)$")

Decision = tuple[str, str]  # ("deny" | "ask", reason)


def words(segment: str) -> list[str]:
    # Backslashes become slashes so Windows paths survive POSIX quoting rules.
    text = segment.replace("\\", "/")
    try:
        tokens = shlex.split(text, posix=True)
    except ValueError:
        tokens = text.split()
    while tokens and (ASSIGNMENT.match(tokens[0]) or tokens[0].lower() in PREFIXES):
        tokens = tokens[1:]
    return tokens


def git_call(tokens: list[str], cwd: Path) -> tuple[str, list[str], Path] | None:
    """(subcommand, its arguments, directory it runs in) for a git call."""
    if not tokens or tokens[0].lower() not in ("git", "git.exe"):
        return None
    i, where = 1, cwd
    while i < len(tokens) and tokens[i].startswith("-"):
        if tokens[i] == "-C" and i + 1 < len(tokens):
            where = where / tokens[i + 1]
        i += 2 if tokens[i] in GIT_OPTS_WITH_VALUE else 1
    if i >= len(tokens):
        return None
    return tokens[i], tokens[i + 1 :], where


def without_redirects(args: list[str]) -> list[str]:
    kept, skip = [], False
    for arg in args:
        if skip:
            skip = False
        elif REDIRECT.match(arg):
            skip = arg.endswith((">", "<"))  # the file is the next word
        else:
            kept.append(arg)
    return kept


def change_dir(args: list[str], here: Path) -> Path:
    """Where a ``cd`` leads, or ``here`` when that cannot be known."""
    targets = [a for a in args if not a.startswith("-") and a.lower() != "/d"]
    if "-" in args or len(targets) > 1 or any(UNRESOLVED.search(t) for t in targets):
        return here
    there = here / Path(targets[0] if targets else "~").expanduser()
    return there if there.is_dir() else here


def repo_root(where: Path) -> str:
    """One key for every folder of the same checkout."""
    return c.git(where, "rev-parse", "--show-toplevel") or str(where)


def branch_after(
    sub: str, args: list[str], where: Path, branch: str | None, protected: list[str]
) -> str | None:
    """The branch a ``git switch`` or ``git checkout`` leaves checked out; None when it cannot be known."""
    for i, arg in enumerate(args):
        if arg.startswith(("--create=", "--force-create=", "--orphan=")):
            return arg.split("=", 1)[1]
        if NEW_BRANCH.match(arg):
            return args[i + 1] if i + 1 < len(args) else None
    if "--detach" in args or "-d" in args or "-" in args:
        return None
    names = [a for a in args if not a.startswith("-")]
    if sub == "checkout" and ("--" in args or len(names) > 1):
        return branch  # restores files, stays on the branch
    if not names:
        return branch
    name = names[0]
    if UNRESOLVED.search(name):
        return None
    if sub == "checkout" and name not in protected and (where / name).exists():
        if c.git(where, "rev-parse", "--verify", "--quiet", f"refs/heads/{name}") is None:
            return branch  # a file, not a branch
    return name


def branch_name(refspec: str) -> str:
    dest = refspec.lstrip("+").split(":")[-1]
    return dest[len("refs/heads/") :] if dest.startswith("refs/heads/") else dest


def check_push(args: list[str], branch: str | None, protected: list[str]) -> Decision | None:
    force = any(a in ("--force", "-f") or a.startswith("--force-with-lease") for a in args)
    if "--mirror" in args:
        return "deny", "git push --mirror rewrites every branch on the remote"
    refspecs = [a for a in args if not a.startswith("-")][1:]  # first one is the remote
    targets = {branch_name(r) for r in refspecs} if refspecs else {branch}
    hits = sorted(t for t in targets if t in protected)
    if hits:
        if force or any(r.startswith("+") for r in refspecs):
            return "deny", f"force push to protected branch {hits[0]}"
        if refspecs:
            return "deny", f"pushing to protected branch {hits[0]}; open a pull request"
        return "deny", f"you are on protected branch {hits[0]}; push a feature branch"
    if force or any(r.startswith("+") for r in refspecs):
        return "ask", "force push rewrites history on the remote"
    if "--all" in args:
        return "ask", "git push --all pushes every local branch"
    return None


def check_git(sub: str, args: list[str], branch: str | None, protected: list[str]) -> Decision | None:
    if "--no-verify" in args or (sub == "commit" and "-n" in args):
        return "deny", "--no-verify skips the git hooks (pre-commit checks)"
    if sub == "add" and any(c.is_secret_file(c.basename(a)) for a in args):
        return "deny", "staging a secret file; keep it out of git (.gitignore)"
    if sub == "commit" and branch in protected:
        return "deny", f"you are on protected branch {branch}; create a branch first"
    if sub == "push":
        return check_push(args, branch, protected)
    if sub == "reset" and "--hard" in args:
        return "ask", "git reset --hard discards uncommitted work"
    if sub == "clean" and any(a.startswith("-") and "f" in a.lstrip("-") for a in args):
        return "ask", "git clean -f deletes untracked files"
    return None


def read_targets(name: str, args: list[str]) -> list[str]:
    """The arguments of a reader command that name files (a search pattern is not a file)."""
    if name not in SEARCHERS:
        return args
    files: list[str] = []
    pattern_given, skip = False, False
    for i, arg in enumerate(args):
        if skip:
            skip = False
            if args[i - 1].lower() in ("-path", "-literalpath"):
                files.append(arg)  # Select-String -Path file
            continue
        low = arg.lower()
        if (
            arg in PATTERN_OPTS
            or low == "-pattern"
            or arg.startswith(("--regexp=", "--file="))
            or low.startswith("/c:")
        ):
            pattern_given = True
        if arg.startswith("-") or (name == "findstr" and FINDSTR_OPT.match(arg)):
            skip = arg in VALUE_OPTS or low in PS_VALUE_OPTS
            continue
        files.append(arg)
    return files if pattern_given else files[1:]


def is_dangerous_target(arg: str) -> bool:
    target = arg.strip("'\"").lower().rstrip("*").rstrip("/") or "/"
    if arg.strip("'\"") in ("*", "./*", "~/*", "/*"):
        return True
    return target in DANGEROUS_TARGETS or bool(DRIVE_ROOT.match(target))


def check_rm(tokens: list[str]) -> Decision | None:
    flags = [t.lower() for t in tokens[1:] if t.startswith("-")]
    recursive = any(
        f in ("--recursive", "-recurse", "-r") or (not f.startswith("--") and "r" in f[1:]) for f in flags
    )
    if not recursive and tokens[0].lower() not in ("rd", "rmdir"):
        return None
    targets = [t for t in tokens[1:] if not t.startswith("-")]
    for target in targets:
        if is_dangerous_target(target):
            return "deny", f"recursive delete of '{target}' (a root, home or the whole folder)"
    return None


def decide(event: dict) -> Decision | None:
    command = (event.get("tool_input") or {}).get("command")
    if not command:
        return None
    root = c.project_root(event)
    cwd = Path(event.get("cwd") or root)
    protected = c.settings(root)["protected_branches"]
    asked: Decision | None = None
    branches: dict[str, str | None] = {}  # repository -> the branch it is on at this point of the command
    here, outer, closing = cwd, [], 0  # outer: the folders to return to when subshells end
    for segment in SEGMENT_SPLIT.split(command):
        for _ in range(min(closing, len(outer))):
            here = outer.pop()
        text = segment.strip()
        while text.startswith("("):
            outer.append(here)
            text = text[1:].lstrip()
        closing = len(text) - len(text.rstrip(")")) if outer else 0
        tokens = words(text[: len(text) - closing])
        if not tokens:
            continue
        name = tokens[0].lower()
        decision: Decision | None = None
        if tokens[:3] == ["gh", "pr", "merge"] and "--admin" in tokens:
            decision = "deny", "gh pr merge --admin bypasses branch protection"
        elif name in CD_COMMANDS:
            here = change_dir(without_redirects(tokens[1:]), here)
        elif name in RM_COMMANDS:
            decision = check_rm(tokens)
        elif name in READERS and any(c.is_secret_file(c.basename(t)) for t in read_targets(name, tokens[1:])):
            decision = "deny", "printing a secret file would put it in the conversation"
        else:
            call = git_call(tokens, here)
            if call is None:
                continue  # not a command we judge (or a line of a commit message)
            sub, args, where = call
            branch: str | None = None
            if sub in ("switch", "checkout", "commit", "push"):
                repo = repo_root(where)
                if repo not in branches:
                    branches[repo] = c.git(where, "branch", "--show-current")
                branch = branches[repo]
            if sub in ("switch", "checkout"):
                branches[repo] = branch_after(sub, without_redirects(args), where, branch, protected)
                continue
            decision = check_git(sub, args, branch, protected)
        if decision and decision[0] == "deny":
            return decision
        asked = asked or decision
    return asked


def main() -> int:
    try:
        event = c.read_event()
        decision = decide(event)
    except Exception:  # fail-open: a broken hook must not stop work
        if c.debug():
            raise
        return 0
    if decision is None:
        return 0
    kind, reason = decision
    if kind == "ask":
        c.ask("PreToolUse", reason)
        return 0
    return c.deny(HOOK, reason + ".")


if __name__ == "__main__":
    sys.exit(main())
