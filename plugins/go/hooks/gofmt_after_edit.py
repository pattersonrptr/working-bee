"""PostToolUse hook for Edit and Write: gofmt formats the Go file just changed.

1. ``gofmt`` gets the file on stdin, with no arguments, from the project root.
   The file is written only when the result is different, with the line
   endings it had. If it changed while gofmt was running, it is left alone.
2. A syntax error is handed back to Claude next to the tool result
   (``"decision": "block"``), so it fixes it while the file is still fresh.
   The file stays as it is.
3. If gofmt crashes, hangs or cannot start, or the file cannot be written,
   Claude gets a note. If gofmt cannot be found, Claude is told once per
   session, not on every edit.

Which gofmt runs: the first one on PATH. Relative PATH entries and anything
inside the project are skipped, so a repository cannot put its own there.
The hook itself installs and downloads nothing. If that gofmt is a version
manager's shim (asdf, mise, goenv), the shim picks the version: it may read the
project's version file and, depending on its settings, install a missing one.

Files in a ``vendor`` or ``testdata`` folder are left alone: vendored code is
not ours, and test data may be badly formatted on purpose.

Settings: the ``"go"`` object in the project's ``.claude/working-bee.json``.
``format: false`` never writes the file, but syntax errors still go back.
``report: false`` formats and hands nothing back. With both off, nothing runs.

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

PLUGIN = "go"
PROJECT_FILE = Path(".claude") / "working-bee.json"
DEFAULTS: dict[str, Any] = {"format": True, "report": True}
SKIPPED_FOLDERS = {"vendor", "testdata"}
STDIN_NAME = b"<standard input>"  # what gofmt calls the file in its messages
POSITION = re.compile(rb"(?:.*:)?\d+(?::\d+)?: ")  # a //line directive changes the name, may drop the column
CRASH = (b"panic: ", b"fatal error: ")
UNSAFE = {"Cc", "Cf", "Cs", "Zl", "Zp"}  # control, format, surrogate, line and paragraph separators
MAX_LINES = 20
MAX_WIDTH = 200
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


def in_project(tool: Path, root: Path) -> bool:
    """Whether the tool, or any folder on the way to it, is inside the project, links followed."""
    return any(path.resolve().is_relative_to(root) for path in (tool, *tool.parents))


def find_gofmt(root: Path) -> str | None:
    """The first gofmt on PATH that the project did not put there.

    Not ``shutil.which``: on Windows it looks in the current folder first, and it accepts relative entries.
    """
    names = ["gofmt.exe", "gofmt.cmd", "gofmt.bat"] if os.name == "nt" else ["gofmt"]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not Path(entry).is_absolute():  # an empty entry means the current folder
            continue
        for name in names:
            tool = Path(entry) / name
            if os.path.isfile(tool) and os.access(tool, os.X_OK) and not in_project(tool, root):
                return str(tool)
    return None


def clean(text: str) -> str:
    """One line that is safe to show: no control characters, at most MAX_WIDTH characters."""
    text = text.replace("\t", " ")
    return "".join(char for char in text if unicodedata.category(char) not in UNSAFE)[:MAX_WIDTH]


def quote(lines: list[bytes]) -> str:
    """The first MAX_LINES lines of gofmt's output, cleaned."""
    return "\n".join(clean(line.decode("utf-8", "replace")) for line in lines[:MAX_LINES])


def syntax_errors(lines: list[bytes], name: str) -> list[bytes]:
    """The lines that report a syntax error, with the file's name in place of ``<standard input>``."""
    if any(line.startswith(CRASH) for line in lines):  # a panic is exit 2 too, and may show a position
        return []
    found = [line for line in lines if POSITION.match(line)]
    return [
        name.encode() + line.removeprefix(STDIN_NAME) if line.startswith(STDIN_NAME) else line
        for line in found
    ]


def warn_once(event: dict[str, Any], message: str) -> str | None:
    """The message the first time in a session, None afterwards."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        return message
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("session_id") or "unknown"))[:80]
    marker = Path(data) / f"gofmt-missing-{session}"
    if marker.exists():
        return None
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    except OSError:
        pass
    return message


def run_gofmt(gofmt: str, root: Path, rel: str, write: bool) -> dict[str, Any] | None:
    """Format the file (when ``write`` is on). Returns what Claude should know, or None."""
    name = clean(rel) if len(rel) <= 100 else "..." + clean(rel[-97:])  # leaves room for the message
    source = (root / rel).read_bytes()
    try:
        result = subprocess.run([gofmt], cwd=str(root), input=source, capture_output=True, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return context(f"gofmt did not finish in {TIMEOUT} seconds, so {name} was not formatted.")
    except OSError as error:
        return context(f"gofmt could not start, so {name} was not formatted: {error.strerror}")

    # cut first: a line can be megabytes long
    lines = [line[: 4 * MAX_WIDTH] for line in result.stderr.split(b"\n") if line.strip()]
    if result.returncode == 2 and (syntax := syntax_errors(lines, name)):
        reason = f"gofmt found a syntax error in {name}. Output of gofmt:\n{quote(syntax)}"
        return {"decision": "block", "reason": reason}
    if result.returncode != 0 or (source and not result.stdout):
        failed = f"gofmt failed (exit {result.returncode}), so {name} was not formatted."
        return context(f"{failed} Output of gofmt:\n{quote(lines) or 'none'}")

    # gofmt writes LF, but keeps the blank space around a file with no package line as it was, CRLF included
    formatted = result.stdout.replace(b"\r\n", b"\n")
    crlf = source.count(b"\r\n")
    if crlf > source.count(b"\n") - crlf:
        formatted = formatted.replace(b"\n", b"\r\n")
    if write and formatted != source and (root / rel).read_bytes() == source:
        try:
            (root / rel).write_bytes(formatted)
        except OSError as error:  # a full disk can leave half a file
            return context(
                f"gofmt ran, but {name} could not be written: {error.strerror}. Check its content."
            )
    return None


def handle(event: dict[str, Any]) -> dict[str, Any] | None:
    """The JSON to print, or None for nothing to say."""
    raw = (event.get("tool_input") or {}).get("file_path")
    if not raw or Path(raw).suffix.lower() != ".go":
        return None
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()).resolve()
    path = Path(raw) if Path(raw).is_absolute() else root / raw
    try:
        rel = path.resolve().relative_to(root).as_posix()
    except ValueError:
        return None  # outside the project: not ours to reformat
    if not (root / rel).is_file() or SKIPPED_FOLDERS & set(rel.split("/")[:-1]):
        return None
    conf = settings(root)
    if not (conf["format"] or conf["report"]):
        return None
    gofmt = find_gofmt(root)
    if gofmt is not None:
        out = run_gofmt(gofmt, root, rel, conf["format"])
        return out if conf["report"] else None
    if not conf["report"]:
        return None
    note = warn_once(
        event,
        f"{PLUGIN}: gofmt was not found on PATH, so Go files are not being formatted (a copy inside the "
        "project is not used). Tell the user once; do not install anything without asking.",
    )
    return context(note) if note else None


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
