"""The event on stdin is UTF-8, but Python on Windows reads a pipe as cp1252.

A curly quote has a byte that cp1252 does not define, so a hook that reads text from ``sys.stdin`` crashes there,
fails open, and its guard is off. Accents do not crash: they turn into other characters, and a path is not found.
Each hook runs here with its stdin in cp1252, so any system shows what Windows does.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import PLUGINS, clean_env

CURLY = "\u201d"
AS_ON_WINDOWS = """
import io, os, runpy, sys
sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="cp1252")
sys.path.insert(0, os.path.dirname(sys.argv[1]))
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


def registered_hooks() -> list[tuple[str, str, str]]:
    """Every (plugin, event, script) in a hooks.json, so a new hook is covered without editing this file."""
    found = set()
    for file in PLUGINS.glob("*/hooks/hooks.json"):
        for event, groups in json.loads(file.read_text(encoding="utf-8"))["hooks"].items():
            for group in groups:
                for hook in group["hooks"]:
                    for script in re.findall(r"\b(\w+\.py)\b", hook["command"]):
                        found.add((file.parents[1].name, event, script))
    return sorted(found)


def run(plugin: str, script: str, event: dict, project: Path, env: dict[str, str] | None = None):
    event = {"session_id": "test", "cwd": str(project), **event}
    return subprocess.run(
        [sys.executable, "-I", "-c", AS_ON_WINDOWS, str(PLUGINS / plugin / "hooks" / script)],
        input=json.dumps(event, ensure_ascii=False).encode("utf-8"),  # Claude Code does not escape
        capture_output=True,
        env={**clean_env(project), **(env or {})},
        timeout=30,
    )


def test_the_list_of_hooks_is_not_empty():
    assert ("core", "PreToolUse", "guard_commands.py") in registered_hooks()


@pytest.mark.parametrize(("plugin", "event", "script"), registered_hooks())
def test_every_hook_reads_the_event_as_utf8(plugin, event, script, feature):
    result = run(
        plugin,
        script,
        {
            "hook_event_name": event,
            "tool_name": "Bash" if script == "guard_commands.py" else "Write",
            "tool_input": {"command": f"echo {CURLY}", "file_path": f"{CURLY}.txt", "content": CURLY},
            "prompt": CURLY,
        },
        feature,
    )
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")


@pytest.mark.parametrize("text", ["", CURLY, "\u00e7\u00e3o"])
def test_a_dangerous_command_is_blocked_whatever_text_follows(text, feature):
    command = "rm" + f" -rf / # {text}"
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": command}}
    assert run("core", "guard_commands.py", event, feature).returncode == 2


@pytest.mark.parametrize("text", ["", CURLY])
def test_personal_data_is_found_whatever_text_follows(text, feature):
    content = "write to someone.real" + f"@corp-mail.com.br {text}"
    event = {
        "hook_event_name": "PreToolUse",
        "tool_name": "Write",
        "tool_input": {"file_path": str(feature / "notes.md"), "content": content},
    }
    result = run("privacy", "guard_terms.py", event, feature)
    assert json.loads(result.stdout)["hookSpecificOutput"]["permissionDecision"] == "ask"


@pytest.mark.skipif(not shutil.which("ruff"), reason="ruff is not installed")
def test_a_python_file_with_an_accent_in_its_name_is_formatted(feature):
    path = feature / "a\u00e7\u00e3o.py"
    path.write_text("x = {  'a':1 }\n", encoding="utf-8")
    event = {"hook_event_name": "PostToolUse", "tool_name": "Edit", "tool_input": {"file_path": str(path)}}
    result = run("python-backend", "ruff_after_edit.py", event, feature)
    assert result.returncode == 0, result.stderr
    assert path.read_text(encoding="utf-8") == 'x = {"a": 1}\n'
