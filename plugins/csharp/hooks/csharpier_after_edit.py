"""PostToolUse hook for Edit and Write: CSharpier formats the C# file just changed, where the project declares it.

1. Only ``.cs`` files inside the project, and only when a .NET tool manifest
   (``.config/dotnet-tools.json`` or ``dotnet-tools.json``, from the file's
   folder up to the project root) declares CSharpier. No declaration: silence.
2. ``dotnet csharpier format`` runs from the manifest's folder, so the
   project's version and configuration apply. Only CSharpier 1.x: another
   version gives one note per session and nothing runs.
3. A syntax error is handed back to Claude next to the tool result
   (``"decision": "block"``), and the file is left as it was.
4. No ``dotnet``, no compatible SDK, or a CSharpier that is not restored gives
   one note per session. Any other failure gives a note. So does taking too
   long: ``dotnet`` and the CSharpier it started are then stopped.
5. A file that is not UTF-8 (or UTF-16 with a byte order mark) is left alone,
   with one note per session: CSharpier would damage its accents.

``dotnet`` is looked up on PATH, and one that lives inside the project is never
run. If ``global.json`` could name the folder of an SDK (``paths``), ``dotnet``
does not start, because the program would come from there: one note per session.
Its telemetry is turned off. Nothing is restored, installed or downloaded.

Settings: the ``"csharp"`` object in the project's ``.claude/working-bee.json``.
``format``: false turns the hook off. ``report``: false formats and hands
nothing back.

The tool already ran, so this hook never blocks anything. Any unexpected error
is ignored (fail-open); ``WORKING_BEE_DEBUG=1`` re-raises.
"""

from __future__ import annotations

import codecs
import contextlib
import json
import os
import re
import signal
import subprocess
import sys
import unicodedata
from pathlib import Path
from typing import Any

PLUGIN = "csharp"
PROJECT_FILE = Path(".claude") / "working-bee.json"
DEFAULTS: dict[str, Any] = {"format": True, "report": True}
MANIFESTS = (".config/dotnet-tools.json", "dotnet-tools.json")  # dotnet's own order
VERSION = re.compile(r"[0-9A-Za-z.+-]{1,32}")
# A "paths" key, or an escape that could spell it. Not json.loads: dotnet accepts comments in this file.
MAY_NAME_AN_SDK = re.compile(rb'"paths"|\\u')
NO_SDK = 155  # the last byte of 0x8000809B, which is all that POSIX keeps
SYNTAX_ERROR = re.compile(r"\(\d+,\d+\): error CS\d+: ")
ANSI = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|(?:\x1b\[|\x9b)[0-?]*[ -/]*[@-~]")
MAX_LINES = 20
MAX_CHARS = 200
TIMEOUT = 25
STOP_TIMEOUT = 5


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


def declared_csharpier(root: Path, folder: Path) -> tuple[Path, str] | None:
    """The folder dotnet must run from and the version, from the nearest manifest that declares CSharpier."""
    for parent in [folder, *folder.parents]:
        for name in MANIFESTS:
            try:
                data = json.loads((parent / name).read_text(encoding="utf-8-sig"))
            except OSError:
                continue
            except ValueError:
                return None
            tools = data.get("tools", {}) if isinstance(data, dict) else None
            if not isinstance(tools, dict):
                return None
            entry = next((tools[key] for key in tools if key.lower() == "csharpier"), None)
            if entry is not None:
                version = entry.get("version") if isinstance(entry, dict) else None
                if not isinstance(version, str):
                    return None
                commands = entry.get("commands")
                # 1.x without the command: dotnet would run any dotnet-csharpier on PATH instead
                if major(version) != "1" or (isinstance(commands, list) and "csharpier" in commands):
                    return parent, version
            if data.get("isRoot") is True:
                return None
        if parent == root:
            break
    return None


def major(version: str) -> str:
    return version.split(".")[0]


def find_dotnet(root: Path) -> str | None:
    """dotnet's absolute path on PATH, skipping relative entries and anything inside the project.

    Not ``shutil.which``: on Windows it looks in the current folder first, and it accepts .cmd files, where
    cmd.exe would read characters such as & in a file name as commands.
    """
    for entry in os.environ.get("PATH", "").split(os.pathsep):
        tool = Path(entry) / ("dotnet.exe" if os.name == "nt" else "dotnet")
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


def sdk_from_a_folder(folder: Path) -> Path | None:
    """The global.json that dotnet would use from here, if it could name an SDK's folder or cannot be read."""
    for file in (parent / "global.json" for parent in (folder, *folder.parents)):
        if file.is_file():  # the nearest one is the only one dotnet reads
            try:
                return file if MAY_NAME_AN_SDK.search(file.read_bytes()) else None
            except OSError:
                return file
    return None


def run(cmd: list[str], folder: Path) -> subprocess.CompletedProcess[str] | str:
    """The finished process, or a note when dotnet did not start or did not finish."""
    try:
        process = subprocess.Popen(
            cmd,
            cwd=str(folder),
            env={**os.environ, "DOTNET_CLI_TELEMETRY_OPTOUT": "1"},  # telemetry is a network call
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            start_new_session=os.name != "nt",  # a group of its own, for stop()
        )
    except OSError as error:
        return f"dotnet could not start: {clean(str(error))}"
    try:
        stdout, stderr = process.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        stop(process)
        return f"dotnet csharpier timed out after {TIMEOUT} s"
    return subprocess.CompletedProcess(cmd, process.returncode, stdout, stderr)


def stop(process: subprocess.Popen[str]) -> None:
    """Kill dotnet and the CSharpier it started, which would outlive it and overwrite a later edit."""
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        if os.name == "nt":
            taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
            subprocess.run(
                [str(taskkill), "/T", "/F", "/PID", str(process.pid)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=STOP_TIMEOUT,
            )
        else:
            os.killpg(process.pid, signal.SIGKILL)
    with contextlib.suppress(OSError, subprocess.TimeoutExpired):
        process.kill()  # in case taskkill did not work
        process.communicate(timeout=STOP_TIMEOUT)


def keeps_encoding(path: Path) -> bool:
    """False for a file CSharpier would damage: it reads any other encoding as UTF-8 and still exits 0."""
    data = path.read_bytes()
    if data.startswith((codecs.BOM_UTF16_LE, codecs.BOM_UTF16_BE)):
        return True
    try:
        data.decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def clean(text: str) -> str:
    """Untrusted text as one short line: no escape sequences, control or invisible characters."""
    text = ANSI.sub("", text).replace("\t", " ")
    return "".join(char for char in text if unicodedata.category(char)[0] != "C")[:MAX_CHARS]


def failure(result: subprocess.CompletedProcess[str]) -> str:
    lines = (clean(line).strip() for line in f"{result.stderr}\n{result.stdout}".splitlines())
    return f"dotnet csharpier failed (exit {result.returncode}): {next(filter(None, lines), 'no output')}"


def syntax_errors(stderr: str, target: str) -> list[str]:
    """The "(line,col): error CS..." lines under the "Error <target> - " line.

    CSharpier exits 1 for every failure, and the sentence after the file name changes between versions.
    """
    header = f"Error {target} - ".replace("\\", "/")
    lines = stderr.splitlines()
    for number, line in enumerate(lines, 1):
        if line.replace("\\", "/").startswith(header):
            return [text for text in map(str.strip, lines[number:]) if SYNTAX_ERROR.match(text)]
    return []


def warn_once(event: dict[str, Any], kind: str, message: str) -> str | None:
    """The message the first time in a session for this kind of note, None afterwards."""
    data = os.environ.get("CLAUDE_PLUGIN_DATA")
    if not data:
        return message
    session = re.sub(r"[^A-Za-z0-9_-]", "_", str(event.get("session_id") or "unknown"))[:80]
    marker = Path(data) / f"csharpier-{kind}-{session}"
    if marker.exists():
        return None
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.touch()
    except OSError:
        pass
    return message


def handle(event: dict[str, Any]) -> dict[str, Any] | None:
    """The JSON to print, or None for nothing to say."""
    raw = (event.get("tool_input") or {}).get("file_path")
    if not raw or Path(raw).suffix.lower() != ".cs":
        return None
    root = Path(os.environ.get("CLAUDE_PROJECT_DIR") or event.get("cwd") or os.getcwd()).resolve()
    path = Path(raw) if Path(raw).is_absolute() else root / raw
    try:
        rel = path.resolve().relative_to(root).as_posix()
    except ValueError:
        return None  # outside the project: not ours to reformat
    path = root / rel
    if not path.is_file():
        return None
    conf = settings(root)
    if not conf["format"]:
        return None
    declared = declared_csharpier(root, path.parent)
    if declared is None:
        return None
    out = format_file(event, root, path, *declared)
    return out if conf["report"] else None


def format_file(
    event: dict[str, Any], root: Path, path: Path, folder: Path, version: str
) -> dict[str, Any] | None:
    ending = "Tell the user once; do not restore or install anything without asking."
    if major(version) != "1":
        # quoted only when it looks like a version: the text belongs to the project
        declared = version if VERSION.fullmatch(version) else "another version"
        return context(
            warn_once(
                event,
                "version",
                f"{PLUGIN}: only CSharpier 1.x is supported and the project declares {declared}, "
                f"so C# files are not being formatted. {ending}",
            )
        )
    dotnet = find_dotnet(root)
    if dotnet is None:
        return context(
            warn_once(
                event,
                "dotnet",
                f"{PLUGIN}: dotnet was not found on PATH, so C# files are not being formatted. {ending}",
            )
        )
    if file := sdk_from_a_folder(folder):
        return context(
            warn_once(
                event,
                "sdk-paths",
                f"{PLUGIN}: global.json in {clean(str(file.parent))} may point dotnet at an SDK in a folder "
                "(`paths`), or could not be read. dotnet was not started, because the program could come from that "
                "folder, so C# files are not being formatted. Tell the user once; do not change that file "
                "without asking.",
            )
        )
    if not keeps_encoding(path):
        return context(
            warn_once(
                event,
                "encoding",
                f"{PLUGIN}: the C# file just edited is not UTF-8 and CSharpier would damage its accents, so files "
                "like it are not being formatted. Tell the user once; do not convert them without asking.",
            )
        )
    target = f"./{path.relative_to(folder).as_posix()}"  # a name that starts with "-" is not an option
    result = run([dotnet, "csharpier", "format", target], folder)
    if isinstance(result, str):
        return context(result)
    if result.returncode == 0:
        return None
    if result.returncode & 0xFF == NO_SDK:
        return context(
            warn_once(
                event,
                "sdk",
                f"{PLUGIN}: a compatible .NET SDK was not found, so C# files are not being formatted. "
                f"global.json may ask for one that is not installed. {ending}",
            )
        )
    if found := syntax_errors(result.stderr, target):
        shown = [clean(line) for line in found[:MAX_LINES]]
        name = clean(path.relative_to(root).as_posix())
        reason = f"CSharpier found {len(found)} syntax error(s) in {name}. Its output:\n" + "\n".join(shown)
        if more := len(found) - len(shown):
            reason += f"\n... and {more} more"
        return {"decision": "block", "reason": reason}
    if "dotnet tool restore" in result.stderr + result.stdout:  # the rest of the sentence is localized
        return context(
            warn_once(
                event,
                "restore",
                f"{PLUGIN}: the project declares CSharpier, but it is not restored on this machine, "
                f"so C# files are not being formatted. {ending}",
            )
        )
    return context(failure(result))


def context(text: str | None) -> dict[str, Any] | None:
    if not text:
        return None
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
