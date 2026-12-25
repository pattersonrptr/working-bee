"""PostToolUse hook for Edit and Write: rustfmt formats the Rust file just changed.

1. ``rustfmt --edition <year>`` gets the file on stdin, from the file's folder,
   so the project's ``rustfmt.toml`` applies and the child modules are not
   touched. The file is written only when the result is different. CRLF line
   endings and a byte order mark are kept. If the file changed while rustfmt
   was running, it is left alone.
2. A syntax error is handed back to Claude next to the tool result
   (``"decision": "block"``), so it fixes it while the file is still fresh.
   The file stays as it is. Rustfmt also reports a piece of code made for
   ``include!()``: for "expected item", the message says so.
3. If rustfmt crashes, hangs or cannot start, or the file cannot be written,
   Claude gets a note. If rustfmt or its toolchain is missing, or one of the
   two checks below stops it, Claude is told once per session, not on every
   edit.

Which files: ``.rs`` files with a ``Cargo.toml`` in their folder or above it,
up to the project root. The edition comes from that manifest, or from its
workspace. If it cannot be read, rustfmt does not run: a guess would report
syntax errors that are not there.

A module whose parent file declares it with ``#[rustfmt::skip]`` is not
written, as with ``cargo fmt``, but its syntax errors still go back. Only the
direct parent is checked.

Which rustfmt runs: the first one on PATH. Relative PATH entries and anything
inside the project are skipped, so a repository cannot put its own there.
rustup's rustfmt picks the toolchain that a ``rust-toolchain`` file names. If
such a file could name a folder (``path``), rustfmt does not run, because the
program would come from there. ``RUSTUP_AUTO_INSTALL=0`` tells rustup not to
download a missing toolchain; older versions may ignore it.

Settings: the ``"rust"`` object in the project's ``.claude/working-bee.json``.
``format: false`` never writes the file, but syntax errors still go back.
``report: false`` formats and hands nothing back. With both off, nothing runs.

The tool already ran, so this hook never blocks anything. Any unexpected error
is ignored (fail-open); ``WORKING_BEE_DEBUG=1`` re-raises.
"""

from __future__ import annotations

import json
import os
import re
import stat
import subprocess
import sys
import unicodedata
from collections.abc import Iterator
from pathlib import Path
from typing import Any

PLUGIN = "rust"
PROJECT_FILE = Path(".claude") / "working-bee.json"
DEFAULTS: dict[str, Any] = {"format": True, "report": True}
TOOLCHAIN_FILES = ("rust-toolchain", "rust-toolchain.toml")
# A slash, an escape, or a "path" key. A multi-line string could hide the key behind a line that starts with #.
MAY_NAME_A_PATH = re.compile(rb"""[/\\]|\"""|'''|path["']?\s*=""")
# Strings come before comments, so a # inside a string is not taken for a comment.
STRING_OR_COMMENT = re.compile(
    r"""(?P<long>\"""(?:\\.|[^\\])*?\"""|'''.*?''')|"(?:\\.|[^"\\\n])*"|'[^'\n]*'|(?P<comment>\#[^\n]*)""",
    re.S,
)
PART = r"""(?:[\w-]+|"[^"]*"|'[^']*')"""
DOTTED = rf"{PART}(?:\s*\.\s*{PART})*"
HEADER = re.compile(rf"\[\[?\s*({DOTTED})\s*\]\]?")
PAIR = re.compile(rf"({DOTTED})\s*=\s*(.*)")
INHERITED = re.compile(r"\{\s*workspace\s*=\s*true\s*\}")
YEAR = re.compile(r"""(["'])([0-9]{4})\1""")
# Rust source in pieces. No piece can fail after a long search, so a hostile file costs one pass.
TOKEN = re.compile(
    r"""(?P<comment>//[^\n]*|/\*.*?(?:\*/|\Z))"""
    r"""|[bc]?r(?P<hashes>\#*)".*?(?:"(?P=hashes)|\Z)|"(?:\\.|[^"\\])*"?|'(?:\\.|[^\\'])'"""  # strings, characters
    r"""|(?P<attribute>\#\s*\[)"""
    r"""|(?P<module>(?:pub\s*(?:\([\w\s:]*\)\s*)?)?\bmod\s+(?:r\#)?(?P<name>\w+)\s*;)"""
    r"""|\w+|\S""",
    re.S,
)
SKIP = re.compile(r"rustfmt(?:::|_)skip|cfg_attr\(.*,rustfmt(?:::|_)skip,?\)")
ERROR = re.compile(rb"error(?:\[E\d+\])?: ")  # error[internal] is a complaint of rustfmt's own
POSITION = re.compile(rb" *--> <stdin>:\d+:\d+")
CRASH = re.compile(rb"thread .*panicked at|error: internal compiler error")
RUSTUP = re.compile(rb"error: .*(?:is not installed|rustup|toolchain)")
UNSAFE = {"Cc", "Cf", "Cs", "Zl", "Zp"}  # control, format, surrogate, line and paragraph separators
BOM = b"\xef\xbb\xbf"
MAX_TOOLCHAIN = 64 * 1024
MAX_FILE = 1024 * 1024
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


def find_rustfmt(root: Path) -> str | None:
    """The first rustfmt on PATH that the project did not put there.

    Not ``shutil.which``: on Windows it looks in the current folder first, and it accepts relative entries.
    Links are not resolved in the result: rustup's rustfmt is a link to rustup, which looks at its own name.
    """
    names = ["rustfmt.exe", "rustfmt.cmd", "rustfmt.bat"] if os.name == "nt" else ["rustfmt"]
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        if not Path(entry).is_absolute():  # an empty entry means the current folder
            continue
        for name in names:
            tool = Path(entry) / name
            if os.path.isfile(tool) and os.access(tool, os.X_OK) and not in_project(tool, root):
                return str(tool)
    return None


def read_file(path: Path, limit: int) -> bytes:
    """The content of a regular file. OSError for a pipe or device, which might never end, or a bigger file."""
    if not stat.S_ISREG(path.stat().st_mode):
        raise OSError(f"{path} is not a regular file")
    with path.open("rb") as file:
        content = file.read(limit + 1)
    if len(content) > limit:
        raise OSError(f"{path} is too large")
    return content


def path_toolchain(folder: Path) -> Path | None:
    """A toolchain file that could point rustup at a folder. Like rustup, look up to the root of the disk."""
    for parent in (folder, *folder.parents):
        for file in (parent / name for name in TOOLCHAIN_FILES):
            if os.path.isdir(file):
                continue
            try:
                lines = read_file(file, MAX_TOOLCHAIN).split(b"\n")
            except (FileNotFoundError, NotADirectoryError):
                continue
            except OSError:
                return file  # it is there and cannot be checked
            if MAY_NAME_A_PATH.search(b"\n".join(line for line in lines if not line.startswith(b"#"))):
                return file
    return None


def manifests(folder: Path) -> Iterator[Path]:
    """Each Cargo.toml in the folder and above it, the nearest first."""
    for parent in (folder, *folder.parents):
        manifest = parent / "Cargo.toml"
        if manifest.exists() and not manifest.is_dir():
            yield manifest


def read_manifest(manifest: Path) -> dict[str, str]:
    """The sections and keys, as ``section.key``, with values as written. Python 3.10 has no TOML reader."""
    text = read_file(manifest, MAX_FILE).decode("utf-8-sig", "replace")
    text = STRING_OR_COMMENT.sub(lambda m: '""' if m["long"] else "" if m["comment"] else m[0], text)
    keys: dict[str, str] = {}
    section = ""
    for line in map(str.strip, text.split("\n")):
        if header := HEADER.fullmatch(line):
            section = re.sub(r"""[\s"']""", "", header[1]) + "."
            keys.setdefault(section, "")
        elif pair := PAIR.fullmatch(line):
            key = section + re.sub(r"""[\s"']""", "", pair[1])
            if INHERITED.fullmatch(pair[2]):
                keys[key + ".workspace"] = "true"
            else:
                keys[key] = pair[2]
    return keys


def find_edition(manifest: Path) -> str | None:
    """The edition of the package, or of the workspace when there is no package. None when it is not clear."""
    keys = read_manifest(manifest)
    value = keys.get("package.edition")
    if not any(key.startswith("package.") for key in keys):
        value = keys.get("workspace.package.edition")
    elif "package.edition.workspace" in keys:
        above = map(read_manifest, manifests(manifest.parent))
        workspaces = (keys for keys in above if any(key.startswith("workspace.") for key in keys))
        value = next(workspaces, {}).get("workspace.package.edition")
    elif value is None:
        return "2015"  # what Cargo assumes
    year = YEAR.fullmatch(value or "")
    return year[2] if year else None


def declares_skipped(source: str, module: str) -> bool:
    """Whether ``mod <module>;`` has a rustfmt skip, with only comments and attributes between the two."""
    skip, depth, start = False, 0, 0
    for token in TOKEN.finditer(source):
        kind = token.lastgroup
        if kind == "comment":
            continue
        if depth:  # inside an attribute, up to its closing bracket
            depth += (token[0] == "[" or kind == "attribute") - (token[0] == "]")
            if not depth and SKIP.fullmatch("".join(source[start : token.start()].split())):
                skip = True
        elif kind == "attribute":
            depth, start = 1, token.end()
        elif skip and token["name"] == module:
            return True
        else:
            skip = False
    return False


def skipped_by_parent(path: Path, root: Path) -> bool:
    """Whether the file that declares this module tells rustfmt to skip it. On stdin rustfmt cannot know."""
    name, folder = path.stem, path.parent
    if name in ("lib", "main"):
        return False
    if name == "mod":
        name, folder = folder.name, folder.parent
    for parent in (
        *(folder / f"{stem}.rs" for stem in ("mod", "lib", "main")),
        folder.parent / f"{folder.name}.rs",
    ):
        if not parent.resolve().is_relative_to(root):
            continue
        try:
            source = read_file(parent, MAX_FILE)
        except OSError:
            continue
        if b"rustfmt" in source and declares_skipped(source.decode("utf-8", "replace"), name):
            return True
    return False


def clean(text: str) -> str:
    """One line that is safe to show: no control characters, at most MAX_WIDTH characters."""
    text = text.replace("\t", " ")
    return "".join(char for char in text if unicodedata.category(char) not in UNSAFE)[:MAX_WIDTH]


def quote(lines: list[bytes]) -> str:
    """The first MAX_LINES lines of rustfmt's output, cleaned."""
    return "\n".join(clean(line.decode("utf-8", "replace")) for line in lines[:MAX_LINES])


def syntax_error(lines: list[bytes], name: str) -> list[bytes]:
    """The lines from the first syntax error on, with the file's name in place of ``<stdin>``.

    The exit code does not tell: an unterminated string exits 101, like a crash.
    """
    if any(CRASH.match(line) for line in lines):
        return []
    start = next((i for i, line in enumerate(lines) if ERROR.match(line)), len(lines))
    if not any(POSITION.match(line) for line in lines[start:]):
        return []
    return [
        line.replace(b"<stdin>", name.encode(), 1) if POSITION.match(line) else line for line in lines[start:]
    ]


def warn_once(event: dict[str, Any], kind: str, message: str) -> str | None:
    """The message the first time in a session for this kind of note, None afterwards."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        return message
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("session_id") or "unknown"))[:80]
    marker = Path(data) / f"rustfmt-{kind}-{session}"
    if marker.exists():
        return None
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    except OSError:
        pass
    return message


def run_rustfmt(
    command: list[str], path: Path, name: str, source: bytes, write: bool
) -> dict[str, Any] | tuple[str, str] | None:
    """Format the file (when ``write`` is on). Returns the reply, or a kind and a note to give once, or None."""
    env = {**os.environ, "RUSTUP_AUTO_INSTALL": "0"}
    try:
        result = subprocess.run(
            command, cwd=str(path.parent), input=source, capture_output=True, timeout=TIMEOUT, env=env
        )
    except subprocess.TimeoutExpired:
        return context(f"rustfmt did not finish in {TIMEOUT} seconds, so {name} was not formatted.")
    except OSError as error:
        return context(f"rustfmt could not start, so {name} was not formatted: {error.strerror}")

    # cut first: a line can be megabytes long
    lines = [line[: 4 * MAX_WIDTH] for line in result.stderr.split(b"\n") if line.strip()]
    if result.returncode != 0 and (syntax := syntax_error(lines, name)):
        hint = ""
        if b"expected item" in syntax[0]:
            hint = "A file used only through include!() is not a module: then this is not an error to fix. "
        reason = f"rustfmt found a syntax error in {name}. {hint}Output of rustfmt:\n{quote(syntax)}"
        return {"decision": "block", "reason": reason}
    if result.returncode != 0 and (rustup := [line for line in lines if RUSTUP.match(line)]):
        return "not-installed", (
            f"{PLUGIN}: rustup could not run rustfmt, so Rust files are not being formatted. Tell the user "
            f"once; do not install anything without asking. Output of rustup:\n{quote(rustup)}"
        )
    if result.returncode != 0 or not result.stdout.strip():
        failed = f"rustfmt failed (exit {result.returncode}), so {name} was not formatted."
        return context(f"{failed} Output of rustfmt:\n{quote(lines) or 'none'}")

    # on stdin rustfmt answers with LF and no byte order mark, whatever the file had
    formatted = result.stdout
    crlf = source.count(b"\r\n")
    if crlf > source.count(b"\n") - crlf:
        formatted = formatted.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    if source.startswith(BOM) and not formatted.startswith(BOM):
        formatted = BOM + formatted
    if write and formatted != source and path.read_bytes() == source:
        try:
            path.write_bytes(formatted)
        except OSError as error:  # a full disk can leave half a file
            return context(
                f"rustfmt ran, but {name} could not be written: {error.strerror}. Check its content."
            )
    return None


def format_file(
    root: Path, path: Path, manifest: Path, source: bytes, write: bool
) -> dict[str, Any] | tuple[str, str] | None:
    """Check that rustfmt may run, and run it. Returns the same as ``run_rustfmt``."""
    if toolchain := path_toolchain(path.parent):
        return "toolchain-path", (
            f"{PLUGIN}: {toolchain.name} in {clean(str(toolchain.parent))} may point rustup at a folder "
            "(`path`), or could not be checked. rustfmt was not started, because the program could come from that "
            "folder, so Rust files are not being formatted. Tell the user once; do not change that file "
            "without asking."
        )
    try:
        edition = find_edition(manifest)
    except OSError:
        edition = None
    if edition is None:
        return "edition", (
            f"{PLUGIN}: the edition could not be read from Cargo.toml in {clean(str(manifest.parent))} or from "
            "its workspace, so its Rust files are not being formatted. Tell the user once."
        )
    rustfmt = find_rustfmt(root)
    if rustfmt is None:
        return "missing", (
            f"{PLUGIN}: rustfmt was not found on PATH, so Rust files are not being formatted (a copy inside "
            "the project is not used). Tell the user once; do not install anything without asking."
        )
    name = clean(path.relative_to(root).as_posix())
    return run_rustfmt(
        [rustfmt, "--edition", edition], path, name, source, write and not skipped_by_parent(path, root)
    )


def handle(event: dict[str, Any]) -> dict[str, Any] | None:
    """The JSON to print, or None for nothing to say."""
    raw = (event.get("tool_input") or {}).get("file_path")
    if not raw or Path(raw).suffix.lower() != ".rs":
        return None
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()).resolve()
    path = (Path(raw) if Path(raw).is_absolute() else root / raw).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None  # outside the project: not ours to reformat
    source = path.read_bytes()
    if not source.removeprefix(BOM).strip():
        return None  # rustfmt turns an empty file into a line break
    conf = settings(root)
    if not (conf["format"] or conf["report"]):
        return None
    manifest = next(manifests(path.parent), None)
    if manifest is None or not manifest.is_relative_to(root):
        return None
    out = format_file(root, path, manifest, source, conf["format"])
    if out is None or not conf["report"]:
        return None
    if isinstance(out, dict):
        return out
    note = warn_once(event, *out)
    return context(note) if note else None


def context(text: str) -> dict[str, Any]:
    return {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}}


def main() -> int:
    try:
        event = json.loads(sys.stdin.buffer.read())  # UTF-8, whatever encoding the machine uses
        out = handle(event if isinstance(event, dict) else {})
        if out:
            print(json.dumps(out))
    except Exception:
        if debug():
            raise
    return 0


if __name__ == "__main__":
    sys.exit(main())
