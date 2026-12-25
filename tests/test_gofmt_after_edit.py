"""go gofmt_after_edit: format the edited Go file, hand back syntax errors. And what /go:test promises.

Most tests use a fake gofmt, written at test time, that logs how it was called and exits with the real tool's
codes. The ones marked ``[real]`` run the gofmt on PATH and skip when there is none.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from conftest import PLUGINS, clean_env, run_hook

GO = PLUGINS / "go"
HOOK = GO / "hooks" / "gofmt_after_edit.py"
REAL = shutil.which("gofmt")

MESSY = b"package main\n\nvar x=1\n"
CLEAN = b"package main\n\nvar x = 1\n"
BROKEN = b"package main\n\nfunc main() {\n\tx := \n}\n"  # gofmt: 5:1: expected operand, found '}'
OLD = 1_000_000_000_000_000_000  # a modification time no write would leave behind

# Like gofmt: formatted text on stdout, always with LF; a syntax error is exit 2 with its line on stderr.
FORMATS = r"""
if source == b"package main\n\nfunc main() {\n\tx := \n}\n":
    sys.stderr.write("<standard input>:5:1: expected operand, found '}'\n")
    sys.exit(2)
sys.stdout.buffer.write(source.replace(b"\r\n", b"\n").replace(b"x=1", b"x = 1"))
"""


def fake_gofmt(folder: Path, body: str = FORMATS) -> Path:
    """Put a gofmt that runs ``body`` in ``folder``; it appends each call to ``calls.jsonl`` there."""
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "fake_gofmt.py"
    script.write_text(
        "import json, os, sys, time\n"
        f"with open({str(folder / 'calls.jsonl')!r}, 'a') as log:\n"
        "    log.write(json.dumps({'args': sys.argv[1:], 'cwd': os.getcwd()}) + '\\n')\n"
        "source = sys.stdin.buffer.read()\n" + body,
        encoding="utf-8",
    )
    if os.name == "nt":
        (folder / "gofmt.cmd").write_text(f'@"{sys.executable}" -I "{script}" %*\n', encoding="utf-8")
    else:
        (folder / "gofmt").write_text(f'#!/bin/sh\nexec "{sys.executable}" -I "{script}" "$@"\n')
        (folder / "gofmt").chmod(0o755)
    return folder


def calls(folder: Path) -> list[dict]:
    log = folder / "calls.jsonl"
    return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def edit(project: Path, path: Path | str, bin_dir: Path | str | None = None, tool: str = "Edit", **env: str):
    event = {
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"file_path": str(path)},
        "tool_response": {},
    }
    if bin_dir is not None:
        env["PATH"] = str(bin_dir)
    return run_hook("gofmt_after_edit.py", event, project, plugin="go", env=env)


def output(result) -> dict:
    assert result.code == 0, result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else {}


def note(out: dict) -> str:
    assert "decision" not in out, out
    return out["hookSpecificOutput"]["additionalContext"]


def write(path: Path, source: bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(source)
    os.utime(path, ns=(OLD, OLD))
    return path


def untouched(path: Path, source: bytes) -> bool:
    return path.read_bytes() == source and path.stat().st_mtime_ns == OLD


def config(project: Path, settings: dict) -> None:
    write(project / ".claude" / "working-bee.json", json.dumps({"go": settings}).encode())


@pytest.fixture
def project(tmp_path: Path) -> Path:
    path = tmp_path / "project"
    write(path / "go.mod", b"module example.com/demo\n\ngo 1.22\n")
    return path


@pytest.fixture
def fake(tmp_path: Path) -> Path:
    return fake_gofmt(tmp_path / "bin")


@pytest.fixture(params=["fake", "real"])
def gofmt(request, tmp_path: Path) -> Path:
    """The folder of a fake gofmt, then of the real one."""
    if request.param == "fake":
        return fake_gofmt(tmp_path / "bin")
    if REAL is None:
        pytest.skip("gofmt not installed")
    return Path(REAL).parent


# --- formatting


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
def test_edited_file_is_formatted(project, gofmt, tool):
    target = write(project / "main.go", MESSY)
    assert output(edit(project, target, gofmt, tool)) == {}
    assert target.read_bytes() == CLEAN


def test_relative_path_is_resolved_from_the_project(project, fake):
    target = write(project / "pkg" / "main.go", MESSY)
    assert output(edit(project, "pkg/main.go", fake)) == {}
    assert target.read_bytes() == CLEAN
    assert [Path(call["cwd"]).resolve() for call in calls(fake)] == [project.resolve()]


def test_formatted_file_is_not_written(project, gofmt):
    target = write(project / "main.go", CLEAN)
    assert output(edit(project, target, gofmt)) == {}
    assert untouched(target, CLEAN)


def test_crlf_is_kept(project, gofmt):
    target = write(project / "main.go", MESSY.replace(b"\n", b"\r\n"))
    assert output(edit(project, target, gofmt)) == {}
    assert target.read_bytes() == CLEAN.replace(b"\n", b"\r\n")


def test_formatted_crlf_file_is_not_written(project, gofmt):
    source = CLEAN.replace(b"\n", b"\r\n")
    target = write(project / "main.go", source)
    assert output(edit(project, target, gofmt)) == {}
    assert untouched(target, source)


def test_file_name_that_looks_like_an_option(project, gofmt):
    target = write(project / "-w.go", MESSY)
    assert output(edit(project, target, gofmt)) == {}
    assert target.read_bytes() == CLEAN


def test_file_name_never_reaches_the_command_line(project, fake):
    output(edit(project, write(project / "-w.go", MESSY), fake))
    assert [call["args"] for call in calls(fake)] == [[]]


def test_a_change_made_while_gofmt_runs_is_not_overwritten(project, tmp_path):
    newer = "package main\n\nvar y = 2\n"
    body = f"open('main.go', 'w', newline='').write({newer!r})\n" + FORMATS
    target = write(project / "main.go", MESSY)
    assert output(edit(project, target, fake_gofmt(tmp_path / "bin", body))) == {}
    assert target.read_bytes() == newer.encode()


# --- syntax errors


def test_syntax_error_goes_back_with_its_line(project, gofmt):
    target = write(project / "pkg" / "main.go", BROKEN)
    out = output(edit(project, target, gofmt))
    assert out["decision"] == "block"
    assert "pkg/main.go:5:1: expected operand" in out["reason"]
    assert "gofmt" in out["reason"] and "<standard input>" not in out["reason"]
    assert untouched(target, BROKEN)


# --- vendored code and test data


@pytest.mark.parametrize(
    "name", ["vendor/a/x.go", "testdata/x.go", "pkg/testdata/src/x.go", "tools/vendor/x.go"]
)
def test_vendor_and_testdata_are_left_alone(project, fake, name):
    target = write(project / name, MESSY)
    assert output(edit(project, target, fake)) == {}
    assert untouched(target, MESSY)
    assert calls(fake) == []


@pytest.mark.parametrize("name", ["vendor.go", "testdata.go", "vendors/x.go", "mytestdata/x.go"])
def test_names_that_only_look_like_vendor_or_testdata_are_formatted(project, fake, name):
    target = write(project / name, MESSY)
    assert output(edit(project, target, fake)) == {}
    assert target.read_bytes() == CLEAN


# --- settings


def test_format_off_leaves_the_file_and_still_reports_syntax_errors(project, fake):
    config(project, {"format": False})
    messy = write(project / "messy.go", MESSY)
    assert output(edit(project, messy, fake)) == {}
    assert untouched(messy, MESSY)
    assert output(edit(project, write(project / "broken.go", BROKEN), fake))["decision"] == "block"


def test_report_off_formats_and_hands_nothing_back(project, fake, tmp_path):
    config(project, {"report": False})
    messy = write(project / "messy.go", MESSY)
    assert output(edit(project, messy, fake)) == {}
    assert messy.read_bytes() == CLEAN
    broken = write(project / "broken.go", BROKEN)
    assert output(edit(project, broken, fake)) == {}
    crashing = fake_gofmt(tmp_path / "crashing", "sys.exit(1)\n")
    assert output(edit(project, broken, crashing)) == {}
    assert output(edit(project, broken, tmp_path / "no-such-folder")) == {}


def test_both_off_runs_nothing(project, fake):
    config(project, {"format": False, "report": False})
    target = write(project / "main.go", MESSY)
    assert output(edit(project, target, fake)) == {}
    assert untouched(target, MESSY)
    assert calls(fake) == []


@pytest.mark.parametrize("content", [b"{not json", b"[]", b'{"go": []}', b'{"go": {"format": "no"}}'])
def test_invalid_settings_fall_back_to_the_defaults(project, fake, content):
    write(project / ".claude" / "working-bee.json", content)
    target = write(project / "main.go", MESSY)
    assert output(edit(project, target, fake)) == {}
    assert target.read_bytes() == CLEAN


# --- finding gofmt


def test_missing_gofmt_is_reported_once_per_session(project, tmp_path):
    empty = tmp_path / "empty-path"
    empty.mkdir()
    data = {"CLAUDE_PLUGIN_DATA": str(tmp_path / "data")}
    first, second = write(project / "a.go", MESSY), write(project / "b.go", MESSY)
    assert "gofmt was not found" in note(output(edit(project, first, empty, **data)))
    assert output(edit(project, second, empty, **data)) == {}
    assert untouched(first, MESSY) and untouched(second, MESSY)


def planted_paths(project: Path) -> dict[str, str]:
    return {
        "nothing": "",
        "current folder": os.curdir,
        "relative folder": "pkg",
        "folder inside the project": str(project / "pkg"),
    }


@pytest.mark.parametrize(
    "case", ["nothing", "current folder", "relative folder", "folder inside the project"]
)
def test_a_gofmt_planted_in_the_project_never_runs(project, case):
    fake_gofmt(project)  # the hook's working directory
    fake_gofmt(project / "pkg")  # the edited file's folder
    target = write(project / "pkg" / "main.go", MESSY)
    assert "gofmt was not found" in note(output(edit(project, target, planted_paths(project)[case])))
    assert calls(project) == calls(project / "pkg") == []
    assert untouched(target, MESSY)


def test_a_planted_gofmt_does_not_hide_the_real_one(project, fake):
    fake_gofmt(project / "pkg")
    target = write(project / "pkg" / "main.go", MESSY)
    path = os.pathsep.join([os.curdir, str(project / "pkg"), str(fake)])
    assert output(edit(project, target, path)) == {}
    assert target.read_bytes() == CLEAN
    assert calls(project / "pkg") == [] and len(calls(fake)) == 1


def symlink(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("this account cannot create symbolic links")


def test_a_link_to_a_gofmt_inside_the_project_never_runs(project, tmp_path):
    name = "gofmt.cmd" if os.name == "nt" else "gofmt"
    planted = fake_gofmt(project / "tools")
    symlink(tmp_path / "links" / name, planted / name)
    target = write(project / "main.go", MESSY)
    assert "gofmt was not found" in note(output(edit(project, target, tmp_path / "links")))
    assert calls(planted) == []


def test_a_link_inside_the_project_to_an_outside_tool_never_runs(project, fake):
    # gofmt -> /bin/sh would run the Go file as a script: the project must not choose the program either
    name = "gofmt.cmd" if os.name == "nt" else "gofmt"
    symlink(project / "tools" / name, fake / name)
    target = write(project / "main.go", MESSY)
    assert "gofmt was not found" in note(output(edit(project, target, project / "tools")))
    assert calls(fake) == []


# --- a tool that fails, and what it prints


@pytest.mark.parametrize(
    "body",
    [
        "sys.stderr.write('panic: runtime error\\n\\ngoroutine 1 [running]:\\n'); sys.exit(2)\n",
        "sys.stderr.write('flag provided but not defined: -x\\nusage: gofmt [flags]\\n'); sys.exit(2)\n",
        "sys.stdout.write('half a file'); sys.stderr.write('killed\\n'); sys.exit(1)\n",
        "sys.exit(0)\n",  # says it worked, returns nothing
    ],
    ids=["panic", "option", "exit-1", "empty-output"],
)
def test_a_failing_gofmt_gives_a_note_and_changes_nothing(project, tmp_path, body):
    target = write(project / "main.go", MESSY)
    assert "gofmt" in note(output(edit(project, target, fake_gofmt(tmp_path / "bin", body))))
    assert untouched(target, MESSY)


def test_a_gofmt_that_cannot_start_gives_a_note(project, tmp_path):
    folder = tmp_path / "bin"
    name = "gofmt.exe" if os.name == "nt" else "gofmt"
    write(folder / name, b"\x00not a program").chmod(0o755)
    target = write(project / "main.go", MESSY)
    assert "gofmt" in note(output(edit(project, target, folder)))
    assert untouched(target, MESSY)


def test_a_gofmt_that_hangs_gives_a_note(project, tmp_path):
    # the same subprocess, with the hook's time limit cut to one second
    code = (
        "import runpy, sys\n"
        f"hook = runpy.run_path({str(HOOK)!r})\n"
        "assert hook['TIMEOUT'] <= 30\n"  # hooks.json gives the hook 60 seconds
        "hook['main'].__globals__['TIMEOUT'] = 1\n"
        "sys.exit(hook['main']())\n"
    )
    folder = fake_gofmt(tmp_path / "bin", "time.sleep(5)\n" + FORMATS)
    target = write(project / "main.go", MESSY)
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code],
        input=json.dumps({"session_id": "test", "tool_input": {"file_path": str(target)}}),
        capture_output=True,
        encoding="utf-8",
        env={**clean_env(project), "PATH": str(folder)},
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert "gofmt" in note(json.loads(proc.stdout))
    assert untouched(target, MESSY)


@pytest.mark.parametrize("prefix", ["<standard input>:1:1: ", "panic: "], ids=["syntax-error", "crash"])
def test_text_from_gofmt_is_cut_and_cleaned(project, tmp_path, prefix):
    body = (
        f"line = {prefix!r} + '\\x1b[31m\\x07\\u202e' + 'A' * 200_000 + '\\n'\n"
        "sys.stderr.buffer.write((line * 50).encode())\n"
        "sys.exit(2)\n"
    )
    target = write(project / "main.go", MESSY)
    out = output(edit(project, target, fake_gofmt(tmp_path / "bin", body)))
    text = out["reason"] if "decision" in out else note(out)
    lines = text.split("\n")
    assert "gofmt" in lines[0] and "AAA" not in lines[0]  # introduced before it is quoted
    quoted = [line for line in lines if "AAA" in line]
    assert 1 <= len(quoted) <= 20
    assert len(lines) <= 22
    assert max(map(len, lines)) <= 200
    assert not re.search(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", text)


# --- nothing to do


@pytest.mark.parametrize("name", ["README.md", "go.mod", "main.go.txt", "main.py"])
def test_other_files_are_left_alone(project, fake, name):
    target = write(project / name, MESSY)
    assert output(edit(project, target, fake)) == {}
    assert untouched(target, MESSY)
    assert calls(fake) == []


def test_file_outside_the_project_is_left_alone(project, fake, tmp_path):
    outside = write(tmp_path / "elsewhere.go", MESSY)
    assert output(edit(project, outside, fake)) == {}
    assert untouched(outside, MESSY)
    assert calls(fake) == []


def test_link_to_a_file_outside_the_project_is_left_alone(project, fake, tmp_path):
    outside = write(tmp_path / "elsewhere.go", MESSY)
    symlink(project / "main.go", outside)
    assert output(edit(project, project / "main.go", fake)) == {}
    assert untouched(outside, MESSY)
    assert calls(fake) == []


@pytest.mark.parametrize("event", [{}, {"tool_input": {}}, {"tool_input": {"file_path": None}}])
def test_unexpected_input_passes_quietly(project, fake, event):
    result = run_hook("gofmt_after_edit.py", event, project, plugin="go", env={"PATH": str(fake)})
    assert output(result) == {}
    assert calls(fake) == []


def test_file_that_no_longer_exists_passes_quietly(project, fake):
    assert output(edit(project, project / "gone.go", fake)) == {}
    assert calls(fake) == []


@pytest.mark.parametrize(("debug", "fails"), [("0", False), ("1", True)])
def test_unexpected_errors_fail_open_unless_debugging(project, debug, fails):
    proc = subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input="not json",
        capture_output=True,
        encoding="utf-8",
        env={**clean_env(project), "WORKING_BEE_DEBUG": debug},
        timeout=30,
    )
    assert HOOK.is_file()
    assert (proc.returncode != 0) == fails, proc.stderr
    assert proc.stdout == ""


# --- found in review, after the tests above were frozen


@pytest.mark.parametrize("source", [b"// package main\r\n", b"\r\nfunc f() {\r\n\tx()\r\n}\r\n"])
def test_crlf_without_a_package_line_is_kept(project, source):
    # gofmt keeps the blank space around a fragment, carriage returns included
    if REAL is None:
        pytest.skip("gofmt not installed")
    target = write(project / "main.go", source)
    for _ in range(2):
        assert output(edit(project, target, Path(REAL).parent)) == {}
        assert untouched(target, source)


@pytest.mark.parametrize(("first", "rest"), [(b"\n", b"\r\n"), (b"\r\n", b"\n")])
def test_mixed_line_endings_follow_the_majority(project, fake, first, rest):
    head, tail = MESSY.split(b"\n", 1)
    target = write(project / "main.go", head + first + tail.replace(b"\n", rest))
    assert output(edit(project, target, fake)) == {}
    assert target.read_bytes() == CLEAN.replace(b"\n", rest)


@pytest.mark.parametrize("directive", ["//line a.y:3", "//line a.y:3:7"])
def test_syntax_error_after_a_line_directive_goes_back(project, directive):
    # gofmt then names the file of the directive, with or without a column
    if REAL is None:
        pytest.skip("gofmt not installed")
    source = f"package main\n\n{directive}\nfunc f( {{\n".encode()
    target = write(project / "main.go", source)
    out = output(edit(project, target, Path(REAL).parent))
    assert out["decision"] == "block"
    assert "main.go" in out["reason"] and "a.y:3:" in out["reason"]
    assert untouched(target, source)


@pytest.mark.parametrize(
    "body",
    [
        "sys.stderr.write('<standard input>:1:1: not a syntax error\\n'); sys.exit(1)\n",
        "sys.stderr.write('panic: main.go:12:3: internal error\\n\\ngoroutine 1:\\n'); sys.exit(2)\n",
    ],
    ids=["exit-1", "panic"],
)
def test_a_failure_that_shows_a_position_is_still_a_note(project, tmp_path, body):
    target = write(project / "main.go", MESSY)
    assert "gofmt" in note(output(edit(project, target, fake_gofmt(tmp_path / "bin", body))))


@pytest.mark.parametrize("path", ["", os.curdir, "tools"])
def test_relative_path_entries_never_run(project, tmp_path, path):
    # outside the project, so only the rule about relative entries can stop them
    folder = fake_gofmt(tmp_path / "elsewhere")
    fake_gofmt(folder / "tools")
    target = write(project / "main.go", MESSY)
    proc = subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input=json.dumps({"session_id": "test", "tool_input": {"file_path": str(target)}}),
        capture_output=True,
        encoding="utf-8",
        env={**clean_env(project), "PATH": path},
        cwd=folder,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert "gofmt was not found" in note(json.loads(proc.stdout))
    assert calls(folder) == calls(folder / "tools") == []


def test_a_file_that_cannot_be_written_gives_a_note(project, fake):
    target = write(project / "main.go", MESSY)
    target.chmod(0o444)
    if os.access(target, os.W_OK):
        pytest.skip("this account can write read-only files")
    assert "main.go" in note(output(edit(project, target, fake)))
    assert untouched(target, MESSY)


# --- the plugin and its skill


def test_plugin_manifest_and_hook_registration():
    manifest = json.loads((GO / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "0.1.0"
    assert manifest["dependencies"] == ["core"]
    assert "userConfig" not in manifest
    (group,) = json.loads((GO / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
    assert set(group["matcher"].split("|")) == {"Edit", "Write", "MultiEdit"}
    assert [hook["command"].split()[-1] for hook in group["hooks"]] == ["gofmt_after_edit.py"]


def skill() -> tuple[dict[str, str], str]:
    _, front, body = (GO / "skills" / "test" / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)
    return dict(line.split(": ", 1) for line in front.splitlines()), body


def test_skill_commands_go_through_the_permission_prompt():
    front, _ = skill()
    assert front["allowed-tools"] == "Read, Grep, Glob"


@pytest.mark.parametrize(
    ("shell", "settings"),
    [
        ("bash", ["GOPROXY=off", "GONOPROXY=none", "GOTOOLCHAIN=local"]),
        ("powershell", ["$env:GOPROXY='off'", "$env:GONOPROXY='none'", "$env:GOTOOLCHAIN='local'"]),
    ],
)
def test_skill_runs_narrow_then_vet_then_everything_offline(shell, settings):
    _, body = skill()
    (block,) = re.findall(rf"```{shell}\n(.*?)```", body, re.S)
    commands = [line for line in block.splitlines() if line.strip() and not line.startswith("#")]
    assert len(commands) == 3
    narrow, vet, everything = commands
    assert " test " in narrow and "-run" in narrow and "./..." not in narrow
    assert vet.endswith(" vet ./...") and everything.endswith(" test ./...")
    for command in commands:  # each one may run in a new shell, so none relies on the one before
        assert all(setting in command for setting in settings), command


def test_skill_finds_the_module_and_never_downloads():
    _, body = skill()
    assert "go.mod" in body and "go.work" in body
    assert re.search(r"\bask\b", body, re.I)
    for command in ("go get", "go mod download", "go mod tidy"):
        assert command in body  # named as things that need a yes first


# --- the event's encoding


def test_the_event_is_read_as_utf8_on_windows_too(project, fake):
    """Python on Windows opens stdin as cp1252, where an accent in a path would turn into other characters."""
    target = write(project / "a\u00e7\u00e3o.go", MESSY)
    code = (
        "import io, runpy, sys; sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='cp1252'); "
        f"runpy.run_path({str(HOOK)!r}, run_name='__main__')"
    )
    event = {
        "session_id": "test",
        "cwd": str(project),
        "tool_name": "Edit",
        "tool_input": {"file_path": str(target)},
    }
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        input=json.dumps(event, ensure_ascii=False).encode("utf-8"),
        capture_output=True,
        env={**clean_env(project), "PATH": str(fake)},
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert target.read_bytes() == CLEAN
