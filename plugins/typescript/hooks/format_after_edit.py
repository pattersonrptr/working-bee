"""PostToolUse hook for Edit and Write: the project's own ESLint, Prettier or Biome on the file just changed.

1. ``eslint --fix``, then ``prettier --write``; or Biome (``check --write``) in
   place of Prettier. Only on that file, and only the tools the project
   configures: the nearest configuration of each tool, from the file's folder up
   to the project root, decides, and the tool runs from that folder. No
   configuration: nothing runs and nothing is said.
2. Between Biome and Prettier the nearer configuration wins, and Biome wins a
   tie. ESLint runs too, unless Biome's configuration is nearer than its own.
3. Errors the tools cannot fix are handed back to Claude next to the tool result
   (``"decision": "block"``), so it fixes them while the file is still fresh.
   Warnings are not. A tool that fails or times out gives a note, and so does
   ESLint when it cannot parse a TypeScript file because its ``.eslintrc`` sets
   no parser for it.
4. If a configured tool is not installed, Claude is told once per session, not on
   every edit.

The tool is the one in the nearest ``node_modules``: its JavaScript entry point,
started with the ``node`` on PATH. Never ``npx``: nothing is downloaded.

Files: ``.ts .tsx .js .jsx .mjs .cjs .mts .cts``, outside ``node_modules``.

Settings: ``fix``, ``format`` and ``report``, all true by default, in the
``"typescript"`` object of the project's ``.claude/working-bee.json``.
``report: false`` hands nothing back, notes included.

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
from urllib.parse import unquote

PLUGIN = "typescript"
PROJECT_FILE = Path(".claude") / "working-bee.json"
DEFAULTS = {"fix": True, "format": True, "report": True}
SUFFIXES = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"}
MAX_LINES = 20
MAX_WIDTH = 200
TIMEOUT = 25

JS = ("js", "mjs", "cjs", "ts", "mts", "cts")
# tool -> (package, name in its "bin", configuration files, key in package.json)
TOOLS: dict[str, tuple[str, str, list[str], str | None]] = {
    "ESLint": (
        "eslint",
        "eslint",
        [f"eslint.config.{ext}" for ext in JS]
        + [".eslintrc", *(f".eslintrc.{ext}" for ext in ("js", "cjs", "json", "yaml", "yml"))],
        "eslintConfig",
    ),
    "Prettier": (
        "prettier",
        "prettier",
        [".prettierrc", *(f".prettierrc.{ext}" for ext in ("json", "yml", "yaml", "json5", "toml", *JS))]
        + [f"prettier.config.{ext}" for ext in JS],
        "prettier",
    ),
    "Biome": (
        "@biomejs/biome",
        "biome",
        ["biome.json", "biome.jsonc", ".biome.json", ".biome.jsonc"],
        None,
    ),
}
TYPESCRIPT = (".ts", ".tsx", ".mts", ".cts")
PARSE_ERROR = " syntax Parsing error"  # how eslint_problems writes one
BIOME_FLAGS = [
    "--no-errors-on-unmatched",  # a file the configuration ignores is not an error
    "--diagnostic-level=error",
    "--max-diagnostics=200",
    "--reporter=github",  # one line per problem
]
BIOME_ERROR = re.compile(
    r"::error title=([^,]*),file=.*?,line=(\d+),endLine=\d+,col=(\d+),endColumn=\d+::(.*)"
)
ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
CAUSE = re.compile(r"×|\w*Error\b")  # Biome prints a location first, ESLint an "Oops!"


def debug() -> bool:
    return os.environ.get("WORKING_BEE_DEBUG") == "1"


def read_object(path: Path) -> dict[str, Any]:
    """The JSON object in a file; empty when the file is missing or is anything else."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def settings(root: Path) -> dict[str, bool]:
    merged = dict(DEFAULTS)
    project = read_object(root / PROJECT_FILE).get(PLUGIN)
    if isinstance(project, dict):
        merged.update({key: project[key] for key in DEFAULTS if isinstance(project.get(key), bool)})
    return merged


def config_folder(tool: str, folders: list[Path]) -> Path | None:
    """The nearest folder that configures the tool."""
    _, _, names, key = TOOLS[tool]
    for folder in folders:
        if any(os.path.isfile(folder / name) for name in names):
            return folder
        if key and read_object(folder / "package.json").get(key) is not None:
            return folder
    return None


def has_flat_config(folder: Path) -> bool:
    return any(os.path.isfile(folder / f"eslint.config.{ext}") for ext in JS)


def configured(folders: list[Path]) -> dict[str, Path]:
    """The tools that apply to the file, in the order they run, each with its configuration's folder."""
    found = {tool: folder for tool in TOOLS if (folder := config_folder(tool, folders))}
    if "Biome" in found:
        distance = {tool: folders.index(folder) for tool, folder in found.items()}
        if distance.get("Prettier", len(folders)) < distance["Biome"]:
            del found["Biome"]
        else:
            found.pop("Prettier", None)
            if distance["Biome"] < distance.get("ESLint", 0):
                del found["ESLint"]
    return found


def entry_point(tool: str, folders: list[Path]) -> Path | None:
    """The JavaScript file behind the nearest installed command. Never a .cmd: cmd.exe would parse the paths."""
    package, name, _, _ = TOOLS[tool]
    for folder in folders:
        home = folder / "node_modules" / package
        entry = read_object(home / "package.json").get("bin")
        if isinstance(entry, dict):
            entry = entry.get(name)
        if isinstance(entry, str) and os.path.isfile(home / entry):
            return home / entry
    return None


def find_node(root: Path) -> str | None:
    """node on PATH, never one the project brings. shutil.which also looks in the current folder on Windows."""
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        node = Path(folder) / ("node.exe" if os.name == "nt" else "node")
        if not node.is_absolute() or not os.path.isfile(node) or not os.access(node, os.X_OK):
            continue
        if not node.resolve().is_relative_to(root):
            return str(node)
    return None


def commands(tool: str, conf: dict[str, bool], folders: list[Path]) -> list[list[str]]:
    """The arguments of each run of the tool, without the file. `folders`: its configuration's, up to the root."""
    fix, layout, report = conf["fix"], conf["format"], conf["report"]
    if tool == "ESLint":
        return [["--format", "json", *(["--fix"] if fix else [])]] if fix or report else []
    if tool == "Prettier":
        # Prettier reads ignore files only in its own folder. Prettier 2 keeps only the last one given, so the
        # configuration folder's .prettierignore, the one it reads there by default, goes last.
        ignores = [
            folder / name for name in (".gitignore", ".prettierignore") for folder in reversed(folders)
        ]
        paths = [arg for path in ignores if os.path.isfile(path) for arg in ("--ignore-path", str(path))]
        return [["--write", "--ignore-unknown", *paths]] if layout else []
    if fix:
        return [["check" if layout else "lint", "--write", *BIOME_FLAGS]]
    runs = [["format", "--write", *BIOME_FLAGS]] if layout else []
    return runs + ([["lint", *BIOME_FLAGS]] if report else [])


def run(cmd: list[str], cwd: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        cmd,
        cwd=str(cwd),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT,
    )


def eslint_problems(result: subprocess.CompletedProcess[str], rel: str) -> list[str] | None:
    """The errors ESLint left, or None if it failed. A configuration may print too: the report is the last list."""
    if result.returncode not in (0, 1):
        return None
    for line in reversed(result.stdout.split("\n")):
        try:
            report = json.loads(line)
        except ValueError:
            continue
        if isinstance(report, list):
            return [
                f"{rel}:{m.get('line', 1)}:{m.get('column', 1)} {m.get('ruleId') or 'syntax'} {m.get('message')}"
                for file in report
                for m in file["messages"]
                if m.get("severity") == 2
            ]
    return None


def can_parse(node: str, args: list[str], folder: Path, rel: str) -> bool:
    """Whether a parse error is the code's fault, not a configuration with no parser for the file.

    ESLint 8 skips TypeScript files on its own, but parses one that is named: as JavaScript, unless the
    ``.eslintrc`` sets a parser. ``--print-config`` tells, overrides included.
    """
    if not rel.lower().endswith(TYPESCRIPT) or has_flat_config(folder):
        return True
    try:
        config = json.loads(run([node, args[0], "--print-config", args[-1]], folder).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return False
    return isinstance(config, dict) and bool(config.get("parser"))


def biome_problems(result: subprocess.CompletedProcess[str], rel: str) -> list[str] | None:
    """The errors Biome left, or None if it failed."""
    found = [m.groups() for line in result.stdout.split("\n") if (m := BIOME_ERROR.match(line))]
    if result.returncode != 0 and not found:
        return None
    # the github format writes % as %25 and a line break as %0A
    return [f"{rel}:{line}:{column} {rule} {unquote(message)}" for rule, line, column, message in found]


def clean(text: str) -> str:
    """Text from a tool or a path is untrusted: one line, no control or invisible characters, not too long."""
    text = "".join(
        " " if unicodedata.category(char) in ("Cc", "Cf", "Zl", "Zp") else char for char in ANSI.sub("", text)
    )
    return " ".join(text.split())[:MAX_WIDTH]


def main_line(text: str) -> str:
    """The line of an error output that names the cause, or its first one."""
    lines = [line for line in map(clean, text.split("\n")) if line]
    return next((line for line in lines if CAUSE.match(line)), lines[0] if lines else "nothing")


def run_all(
    node: str, calls: list[tuple[str, Path, list[str]]], rel: str
) -> tuple[dict[str, str], list[str]]:
    """The problems left (line -> tool) and a note for each failure.

    Biome's ``format`` and ``lint``, one after the other, repeat a syntax error or a failure: each is kept once.
    """
    problems: dict[str, str] = {}
    notes: dict[str, None] = {}
    for tool, folder, args in calls:
        try:
            result = run([node, *args], folder)
        except subprocess.TimeoutExpired:
            notes[f"{tool} timed out after {TIMEOUT} s"] = None
            continue
        except OSError as error:
            notes[clean(f"{tool} did not start: {error}")] = None
            continue
        if tool == "ESLint":
            found = eslint_problems(result, rel)
            errors = [line for line in found or [] if PARSE_ERROR in line]
            if errors and not can_parse(node, args, folder, rel):
                found = [line for line in found if line not in errors]
                text = "ESLint could not parse the file and seems to have no TypeScript parser configured: "
                notes.update(dict.fromkeys(clean(text + line) for line in errors))
        elif tool == "Biome":
            found = biome_problems(result, rel)
        else:  # a syntax error ESLint reported makes Prettier fail too: once is enough
            found = [] if result.returncode == 0 or any(PARSE_ERROR in line for line in problems) else None
        if found is None:
            output = main_line(result.stderr if result.stderr.strip() else result.stdout)
            notes[clean(f"{tool} failed (exit {result.returncode}). Its output: {output}")] = None
        else:
            problems.update(dict.fromkeys(found, tool))
    return problems, list(notes)


def warn_once(event: dict[str, Any], name: str) -> bool:
    """True the first time `name` is missing in a session."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        return True
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("session_id") or "unknown"))[:80]
    marker = Path(data) / f"{name}-missing-{session}"
    if marker.exists():
        return False
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    except OSError:
        pass
    return True


def handle(event: dict[str, Any]) -> dict[str, Any] | None:
    """The JSON to print, or None for nothing to say."""
    raw = (event.get("tool_input") or {}).get("file_path")
    if not raw or Path(raw).suffix.lower() not in SUFFIXES:
        return None
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()).resolve()
    path = (Path(raw) if Path(raw).is_absolute() else root / raw).resolve()
    try:
        relative = path.relative_to(root)
    except ValueError:
        return None  # outside the project: not ours to reformat
    if "node_modules" in relative.parts or not path.is_file():
        return None
    conf = settings(root)
    rel = relative.as_posix()
    folders = [root / parent for parent in relative.parents]  # from the file's folder up to the root
    calls: list[tuple[str, Path, list[str]]] = []  # tool, folder to run in, arguments for node
    missing = []
    for tool, folder in configured(folders).items():
        runs = commands(tool, conf, folders[folders.index(folder) :])
        entry = entry_point(tool, folders) if runs else None
        if entry:
            target = f"./{path.relative_to(folder).as_posix()}"
            calls += [(tool, folder, [str(entry), *args, target]) for args in runs]
        elif runs:
            missing.append(tool)
    node = find_node(root) if calls else None
    problems, notes = run_all(node, calls, rel) if node else ({}, [])
    if not conf["report"]:
        return None

    ask = "Tell the user once; do not install anything without asking."
    if new := [tool for tool in missing if warn_once(event, tool)]:
        notes.append(f"{PLUGIN}: configured here but not found in node_modules: {', '.join(new)}. {ask}")
    if calls and not node and warn_once(event, "node"):
        notes.append(f"{PLUGIN}: node was not found on PATH, so the project's tools cannot run. {ask}")
    out = context("\n".join(notes)) if notes else {}
    if problems:
        shown = list(problems)[: MAX_LINES - len(notes)]
        tools = " and ".join(dict.fromkeys(problems.values()))
        lines = [f"Output of {tools}: {len(problems)} problem(s) left in {rel}", *shown]
        if len(problems) > len(shown):
            lines.append(f"... and {len(problems) - len(shown)} more")
        out.update(decision="block", reason="\n".join(map(clean, lines)))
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
