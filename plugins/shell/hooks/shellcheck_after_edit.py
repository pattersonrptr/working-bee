"""PostToolUse hook for Edit and Write: shellcheck reports problems in the shell script just changed.

1. Only ``.sh`` and ``.bash`` files inside the project. A script whose first
   line names another interpreter (zsh, fish, python3...) is left alone.
2. ``shfmt -w --apply-ignore`` formats the file, only where the project declares shfmt: an
   ``.editorconfig`` between the file and the project root has a key that only
   shfmt reads (``switch_case_indent``, ``binary_next_line``...), or the
   setting ``format`` is true. ``indent_style`` alone does not count.
3. ``shellcheck --severity=warning`` runs next, so its line numbers match the
   formatted file. What it finds is handed back to Claude next to the tool
   result (``"decision": "block"``). It never changes the file.
4. A tool that is missing gives one note per session; one that fails or takes
   too long gives a note. shfmt is never mentioned where it is not declared.

Both run from the project root, so the project's ``.shellcheckrc`` and
``.editorconfig`` apply. They are looked up on PATH, and one that lives inside
the project is never run. Nothing is installed or downloaded.

Settings: the ``"shell"`` object in the project's ``.claude/working-bee.json``.
``format``: true or false, instead of looking at ``.editorconfig``. ``report``:
false hands nothing back and does not start shellcheck.

The tool already ran, so this hook never blocks anything. Any unexpected error
is ignored (fail-open); ``WORKING_BEE_DEBUG=1`` re-raises.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

PLUGIN = "shell"
PROJECT_FILE = Path(".claude") / "working-bee.json"
DEFAULTS: dict[str, Any] = {"format": None, "report": True}  # format None: look at .editorconfig
SUFFIXES = {".sh", ".bash"}
# What shellcheck or shfmt can read, with an optional version (ksh93, bash5.2).
SHELLS = re.compile(r"(sh|bash|dash|ash|ksh|mksh|oksh|busybox|bats)(-?\d[\d.]*)?")
SHFMT_KEYS = {
    "binary_next_line",
    "switch_case_indent",
    "case_indent",
    "space_redirects",
    "keep_padding",
    "function_next_line",
    "block_next_line",
    "shell_variant",
    "language_dialect",
    "simplify",
    "minify",
}
# "./a.sh:2:1: warning: text [SC2164]", without the file name
FINDING = re.compile(r":(\d+:\d+: (?:error|warning|note): .*)")
SYNTAX_ERROR = re.compile(r": error: .*\[SC1\d{3}\]")
# "unknown shebang" and "ash is checked as dash": the shebang of an mksh or ash script is not a problem to fix
SHELLCHECK = ["--format=gcc", "--severity=warning", "--exclude=SC1008,SC2187"]
ANSI = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]")
MAX_LINES = 20
MAX_CHARS = 200
TIMEOUT = 25


def debug() -> bool:
    return os.environ.get("WORKING_BEE_DEBUG") == "1"


def settings(root: Path) -> dict[str, Any]:
    merged = dict(DEFAULTS)
    try:
        data = json.loads((root / PROJECT_FILE).read_text(encoding="utf-8"))
        project = data.get(PLUGIN, {}) if isinstance(data, dict) else {}
    except (OSError, ValueError):
        project = {}  # missing or invalid: core's session brief reports invalid files
    if isinstance(project, dict):
        for key in DEFAULTS:
            if isinstance(project.get(key), bool):
                merged[key] = project[key]
    return merged


def known_shell(path: Path) -> bool:
    """False when the first line names an interpreter that shellcheck and shfmt cannot read."""
    with path.open("rb") as file:
        line = file.readline(512).decode("utf-8", errors="replace").removeprefix("\ufeff")
    if not line.startswith("#!"):
        return True
    words = line[2:].split()
    names = [word.rsplit("/", 1)[-1] for word in words]
    if names and names[0] == "env":
        names = [name for name, word in zip(names, words) if not word.startswith("-") and "=" not in word][1:]
    return bool(names and SHELLS.fullmatch(names[0]))


def declares_shfmt(root: Path, folder: Path) -> bool:
    """Whether an .editorconfig from ``folder`` up to ``root`` has a key that only shfmt reads."""
    for parent in [folder, *folder.parents]:
        try:
            text = (parent / ".editorconfig").read_text(encoding="utf-8-sig", errors="replace")
        except OSError:
            text = ""
        preamble, top = True, False
        for line in text.lower().splitlines():
            key, _, value = (part.strip() for part in line.partition("="))
            if key.startswith("["):
                preamble = False
            elif key in SHFMT_KEYS and value:
                return True
            elif preamble and key == "root":
                top = value == "true"
        if top or parent == root:
            break
    return False


def find_tool(name: str, root: Path) -> str | None:
    """The tool's absolute path on PATH, skipping relative entries and anything inside the project.

    Not ``shutil.which``: on Windows it looks in the current folder first, and it accepts .cmd files, where
    cmd.exe would read characters such as & in a file name as commands.
    """
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        tool = Path(entry) / (f"{name}.exe" if os.name == "nt" else name)
        try:
            if (
                tool.is_absolute()
                and tool.is_file()
                and os.access(tool, os.X_OK)
                # the folder too: a link in the project may point to any program outside it
                and not tool.parent.resolve().is_relative_to(root)
                and not tool.resolve().is_relative_to(root)
            ):
                return str(tool)
        except (OSError, RuntimeError):  # RuntimeError: a loop of links
            continue
    return None


def run(cmd: list[str], root: Path) -> subprocess.CompletedProcess[str] | str:
    """The finished process, or a note when the tool did not start or did not finish."""
    name = Path(cmd[0]).stem
    try:
        return subprocess.run(
            cmd, cwd=str(root), capture_output=True, encoding="utf-8", errors="replace", timeout=TIMEOUT
        )
    except subprocess.TimeoutExpired:
        return f"{name} timed out after {TIMEOUT} s"
    except OSError as error:
        return f"{name} could not start: {clean(str(error))}"


def clean(text: str) -> str:
    """Untrusted text as one short line: no escape sequences, control or invisible characters."""
    text = ANSI.sub("", text).replace("\t", " ")
    return "".join(char for char in text if unicodedata.category(char)[0] != "C")[:MAX_CHARS]


def failure(name: str, result: subprocess.CompletedProcess[str]) -> str:
    lines = (clean(line).strip() for line in f"{result.stderr}\n{result.stdout}".splitlines())
    return f"{name} failed (exit {result.returncode}): {next(filter(None, lines), 'no output')}"


def warn_once(event: dict[str, Any], name: str, message: str) -> str | None:
    """The message the first time in a session for this tool, None afterwards."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        return message
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("session_id") or "unknown"))[:80]
    marker = Path(data) / f"{name}-missing-{session}"
    if marker.exists():
        return None
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    except OSError:
        pass
    return message


def missing(event: dict[str, Any], name: str, effect: str) -> str | None:
    return warn_once(
        event,
        name,
        f"{PLUGIN}: {name} was not found on PATH, so shell scripts are not being {effect}. "
        "Tell the user once; do not install anything without asking.",
    )


def handle(event: dict[str, Any]) -> dict[str, Any] | None:
    """The JSON to print, or None for nothing to say."""
    raw = (event.get("tool_input") or {}).get("file_path")
    if not raw or Path(raw).suffix.lower() not in SUFFIXES:
        return None
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()).resolve()
    path = Path(raw) if Path(raw).is_absolute() else root / raw
    try:
        rel = path.resolve().relative_to(root).as_posix()
    except ValueError:
        return None  # outside the project: not ours to check
    path = root / rel
    if not path.is_file() or not known_shell(path):
        return None
    conf = settings(root)
    target = f"./{rel}"  # a name that starts with "-" is not an option
    notes: list[str | None] = []

    shfmt_failure = None
    if declares_shfmt(root, path.parent) if conf["format"] is None else conf["format"]:
        if shfmt := find_tool("shfmt", root):
            # no formatting flag: any of them makes shfmt ignore .editorconfig
            result = run([shfmt, "-w", "--apply-ignore", target], root)
            if isinstance(result, str):
                notes.append(result)
            elif result.returncode != 0:
                shfmt_failure = failure("shfmt", result)
        elif conf["report"]:
            notes.append(missing(event, "shfmt", "formatted"))
    if not conf["report"]:
        return None

    found: list[str] = []
    if shellcheck := find_tool("shellcheck", root):
        result = run([shellcheck, *SHELLCHECK, target], root)
        if isinstance(result, str):
            notes.append(result)
        else:
            # without the file name: it could look like a finding
            found = FINDING.findall(result.stdout.replace(target, "")) if result.returncode == 1 else []
            if result.returncode != 0 and not found:
                notes.append(failure("shellcheck", result))
    else:
        notes.append(missing(event, "shellcheck", "checked"))
    if not any(SYNTAX_ERROR.search(line) for line in found):  # else shellcheck already says why shfmt failed
        notes.append(shfmt_failure)

    out: dict[str, Any] = {}
    if text := "\n".join(filter(None, notes)):
        out = context(text)
    if found:
        shown = [clean(line) for line in found[:MAX_LINES]]
        reason = f"shellcheck found {len(found)} problem(s) in {clean(rel)}. Its output:\n" + "\n".join(shown)
        if more := len(found) - len(shown):
            reason += f"\n... and {more} more"  # no command to run: the file name is not safe in a shell
        out.update(decision="block", reason=reason)
    return out or None


def context(text: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read())  # bytes: UTF-8, whatever encoding the system uses
        out = handle(event if isinstance(event, dict) else {})
        if out:
            print(json.dumps(out))
    except Exception:
        if debug():
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
