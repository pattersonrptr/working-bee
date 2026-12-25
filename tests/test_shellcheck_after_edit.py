"""shell shellcheck_after_edit: report what shellcheck finds in the edited script; shfmt only where declared.

Most tests use fake tools that log how they were called, so they run where shellcheck and shfmt are missing.
The ``real_`` tests at the end use the real ones and skip without them.
"""

from __future__ import annotations

import importlib.util
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
from conftest import PLUGINS, ROOT, clean_env, run_hook

HOOK = PLUGINS / "shell" / "hooks" / "shellcheck_after_edit.py"
SCRIPT = "#!/bin/bash\ncd /tmp\necho hi\n"
FORMATTED = "#!/bin/bash\n# formatted by the fake shfmt\n"
FINDING = "2:1: warning: Use 'cd ... || exit' or 'cd ... || return' in case cd fails. [SC2164]"
PARSE_ERROR = "2:1: error: Couldn't find 'fi' for this 'if'. [SC1046]"

# --- fake tools --------------------------------------------------------------------------------------------------

FAKE = """\
import json, os, sys, time
with open({log!r}, "a", encoding="utf-8") as log:
    log.write(json.dumps({{"tool": {name!r}, "args": sys.argv[1:], "cwd": os.getcwd()}}) + "\\n")
time.sleep({sleep!r})
if {rewrite!r} is not None:
    with open(sys.argv[-1], "w", encoding="utf-8", newline="\\n") as target:
        target.write({rewrite!r})
sys.stdout.buffer.write({stdout!r}.replace("@", sys.argv[-1]).encode("utf-8"))
sys.stderr.buffer.write({stderr!r}.encode("utf-8"))
sys.exit({code!r})
"""


def windows_launcher() -> bytes:
    """The small .exe pip puts in front of console scripts: it runs the zip appended to it."""
    spec = importlib.util.find_spec("pip")
    assert spec and spec.origin, "these tests need pip on Windows, for its script launcher"
    name = "t64-arm.exe" if platform.machine().lower() == "arm64" else "t64.exe"
    return (Path(spec.origin).parent / "_vendor" / "distlib" / name).read_bytes()


class Tools:
    """A folder outside the project with fake shellcheck and shfmt, and the log of their calls."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.log = folder / "calls.jsonl"
        folder.mkdir(parents=True, exist_ok=True)

    def add(self, name: str, stdout="", stderr="", code=0, sleep=0, rewrite=None, folder: Path | None = None):
        """In ``stdout``, "@" stands for the file name the tool was given."""
        folder = folder or self.folder
        folder.mkdir(parents=True, exist_ok=True)
        source = FAKE.format(
            log=str(self.log),
            name=name,
            stdout=stdout,
            stderr=stderr,
            code=code,
            sleep=sleep,
            rewrite=rewrite,
        )
        if os.name == "nt":
            data = io.BytesIO()
            with zipfile.ZipFile(data, "w") as archive:
                archive.writestr("__main__.py", source)
            python = f'"{sys.executable}"' if " " in sys.executable else sys.executable
            shebang = f"#!{python}\n".encode()  # as pip writes it
            (folder / f"{name}.exe").write_bytes(windows_launcher() + shebang + data.getvalue())
            return
        code_file = folder / f"{name}.fake.py"
        code_file.write_text(source, encoding="utf-8")
        tool = folder / name
        tool.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{code_file}" "$@"\n', encoding="utf-8")
        tool.chmod(0o755)

    def finds(self, *findings: str) -> None:
        self.add("shellcheck", stdout="".join(f"@:{line}\n" for line in findings), code=1)

    @property
    def calls(self) -> list[dict]:
        if not self.log.exists():
            return []
        return [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]

    @property
    def names(self) -> list[str]:
        return [call["tool"] for call in self.calls]


@pytest.fixture
def project(tmp_path: Path) -> Path:
    path = tmp_path / "project"
    path.mkdir()
    return path


@pytest.fixture
def tools(tmp_path: Path) -> Tools:
    """A clean shellcheck and a shfmt that rewrites the file."""
    fakes = Tools(tmp_path / "tools")
    fakes.add("shellcheck")
    fakes.add("shfmt", rewrite=FORMATTED)
    return fakes


# --- helpers -----------------------------------------------------------------------------------------------------


def write(path: Path, text: str = SCRIPT) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return path


def config(project: Path, settings: dict) -> None:
    write(project / ".claude" / "working-bee.json", json.dumps({"shell": settings}))


def edit(project: Path, path: Path | str, where: Tools | str, tool: str = "Edit", session="test", env=None):
    """Run the hook with only ``where`` on PATH."""
    event = {
        "session_id": session,
        "hook_event_name": "PostToolUse",
        "tool_name": tool,
        "tool_input": {"file_path": str(path)},
        "tool_response": {},
    }
    search = str(where.folder) if isinstance(where, Tools) else where
    data = str(project.parent / "plugin-data")
    env = {"PATH": search, "CLAUDE_PLUGIN_DATA": data, **(env or {})}
    return run_hook("shellcheck_after_edit.py", event, project, plugin="shell", env=env)


def output(result) -> dict:
    assert result.code == 0, result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else {}


def note(out: dict) -> str:
    """The text of an output that only informs."""
    assert "decision" not in out, out
    assert out.get("hookSpecificOutput", {}).get("hookEventName") == "PostToolUse", f"no note in {out}"
    return out["hookSpecificOutput"]["additionalContext"]


def link(path: Path, target: Path) -> None:
    try:
        path.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("this machine cannot create symbolic links")


# --- shellcheck reports ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
@pytest.mark.parametrize("name", ["deploy.sh", "lib/util.bash"])
def test_a_finding_goes_back_with_its_line_and_code(project, tools, tool, name):
    tools.finds(FINDING)
    target = write(project / name)
    out = output(edit(project, target, tools, tool))
    assert out["decision"] == "block"
    assert "shellcheck" in out["reason"] and name in out["reason"]
    assert "2:1" in out["reason"] and "SC2164" in out["reason"]
    assert target.read_text(encoding="utf-8") == SCRIPT


def test_shellcheck_runs_from_the_project_with_the_agreed_options(project, tools):
    output(edit(project, write(project / "lib" / "util.sh"), tools))
    (call,) = tools.calls
    assert call["args"][:2] == ["--format=gcc", "--severity=warning"]
    assert call["args"][-1] == "./lib/util.sh"
    assert os.path.samefile(call["cwd"], project)


def test_a_parse_error_goes_back_like_a_finding(project, tools):
    tools.finds(PARSE_ERROR)
    out = output(edit(project, write(project / "a.sh"), tools))
    assert out["decision"] == "block"
    assert "SC1046" in out["reason"]


def test_a_clean_file_has_no_output(project, tools):
    target = write(project / "a.sh")
    assert output(edit(project, target, tools)) == {}
    assert tools.names == ["shellcheck"]
    assert target.read_text(encoding="utf-8") == SCRIPT


def test_relative_path_is_resolved_from_the_project(project, tools):
    tools.finds(FINDING)
    write(project / "a.sh")
    assert output(edit(project, "a.sh", tools))["decision"] == "block"


def test_a_file_name_that_starts_with_a_dash_is_not_an_option(project, tools):
    config(project, {"format": True})
    output(edit(project, write(project / "-w.sh"), tools))
    assert tools.names == ["shfmt", "shellcheck"]
    assert [call["args"][-1] for call in tools.calls] == ["./-w.sh", "./-w.sh"]


# --- shfmt only where the project declares it --------------------------------------------------------------------

SHFMT_KEYS = [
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
]


@pytest.mark.parametrize("key", SHFMT_KEYS)
def test_a_shfmt_key_in_editorconfig_turns_formatting_on(project, tools, key):
    write(project / ".editorconfig", f"root = true\n\n[*.sh]\nindent_style = space\n{key} = true\n")
    target = write(project / "a.sh")
    assert output(edit(project, target, tools)) == {}
    assert target.read_text(encoding="utf-8") == FORMATTED


def test_format_true_turns_formatting_on_without_editorconfig(project, tools):
    config(project, {"format": True})
    target = write(project / "a.sh")
    assert output(edit(project, target, tools)) == {}
    assert target.read_text(encoding="utf-8") == FORMATTED


def test_editorconfig_in_a_folder_between_the_file_and_the_project_counts(project, tools):
    write(project / "ops" / ".editorconfig", "[*]\n  Switch_Case_Indent=true\n")
    target = write(project / "ops" / "bin" / "a.sh")
    output(edit(project, target, tools))
    assert target.read_text(encoding="utf-8") == FORMATTED


def test_shfmt_gets_no_formatting_flag(project, tools):
    # any formatting flag makes shfmt ignore .editorconfig
    write(project / ".editorconfig", "[*]\nindent_size = 4\nswitch_case_indent = true\n")
    output(edit(project, write(project / "lib" / "a.sh"), tools))
    call = tools.calls[0]
    assert call["tool"] == "shfmt"
    assert call["args"] == ["-w", "--apply-ignore", "./lib/a.sh"]
    assert os.path.samefile(call["cwd"], project)


def test_shellcheck_runs_after_shfmt_so_its_lines_match_the_file(project, tools):
    config(project, {"format": True})
    output(edit(project, write(project / "a.sh"), tools))
    assert tools.names == ["shfmt", "shellcheck"]


@pytest.mark.parametrize(
    "editorconfig",
    [
        None,
        "[*]\nindent_style = space\nindent_size = 2\n",
        "[*]\nindent_style = tab\n# switch_case_indent = true\n; binary_next_line = true\n",
        "[switch_case_indent]\nindent_style = tab\n",
    ],
    ids=["no-file", "indent-only", "commented-out", "section-name"],
)
def test_shfmt_does_not_run_when_nothing_declares_it(project, tools, editorconfig):
    if editorconfig:
        write(project / ".editorconfig", editorconfig)
    target = write(project / "a.sh")
    assert output(edit(project, target, tools)) == {}
    assert tools.names == ["shellcheck"]
    assert target.read_text(encoding="utf-8") == SCRIPT


def test_format_false_wins_over_editorconfig(project, tools):
    write(project / ".editorconfig", "[*]\nswitch_case_indent = true\n")
    config(project, {"format": False})
    target = write(project / "a.sh")
    assert output(edit(project, target, tools)) == {}
    assert tools.names == ["shellcheck"]
    assert target.read_text(encoding="utf-8") == SCRIPT


def test_editorconfig_search_stops_at_root_true_and_at_the_project(project, tools):
    write(project.parent / ".editorconfig", "[*]\nswitch_case_indent = true\n")  # outside the project
    output(edit(project, write(project / "a.sh"), tools))
    assert tools.names == ["shellcheck"]
    write(project / ".editorconfig", "[*]\nswitch_case_indent = true\n")
    write(project / "sub" / ".editorconfig", "root = true\n[*]\nindent_style = tab\n")
    output(edit(project, write(project / "sub" / "b.sh"), tools))
    assert tools.names == ["shellcheck", "shellcheck"]


# --- which scripts -----------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "shebang",
    [
        "#!/bin/zsh",
        "#!/usr/bin/env zsh",
        "#!/usr/bin/env -S zsh -f",
        "#! /usr/local/bin/zsh -e",
        "#!/usr/bin/env fish",
        "#!/usr/bin/fish --no-config",
        "#!/usr/bin/env python3",
    ],
)
def test_nothing_runs_on_another_shells_script(project, tools, shebang):
    config(project, {"format": True})
    tools.finds(FINDING)
    text = f"{shebang}\necho hi\n"
    target = write(project / "a.sh", text)
    assert output(edit(project, target, tools)) == {}
    assert tools.calls == []
    assert target.read_text(encoding="utf-8") == text


@pytest.mark.parametrize(
    "first_line",
    [
        "#!/bin/sh",
        "#!/usr/bin/env bash",
        "#!/usr/bin/env -S bash -e",
        "#!/usr/bin/env -S LC_ALL=C bash",
        "#! /bin/dash",
        "#!/bin/ksh93",
        "#!/bin/busybox sh",
        "# a library with no shebang, unlike zsh or fish",
    ],
)
def test_shells_that_shellcheck_knows_are_checked(project, tools, first_line):
    output(edit(project, write(project / "a.sh", f"{first_line}\necho hi\n"), tools))
    assert tools.names == ["shellcheck"]


@pytest.mark.parametrize("name", ["README.md", "app.py", "script", "a.zsh", "a.sh.txt"])
def test_other_files_are_left_alone(project, tools, name):
    config(project, {"format": True})
    target = write(project / name)
    assert output(edit(project, target, tools)) == {}
    assert tools.calls == []
    # the same content under a shell name does run
    output(edit(project, write(project / "a.sh"), tools))
    assert tools.names == ["shfmt", "shellcheck"]


def test_a_file_outside_the_project_is_left_alone(project, tools):
    config(project, {"format": True})
    outside = write(project.parent / "outside.sh")
    assert output(edit(project, outside, tools)) == {}
    assert output(edit(project, "../outside.sh", tools)) == {}
    assert tools.calls == []
    assert outside.read_text(encoding="utf-8") == SCRIPT


def test_a_link_to_a_file_outside_the_project_is_left_alone(project, tools):
    config(project, {"format": True})
    outside = write(project.parent / "outside.sh")
    link(project / "inside.sh", outside)
    assert output(edit(project, project / "inside.sh", tools)) == {}
    assert tools.calls == []
    assert outside.read_text(encoding="utf-8") == SCRIPT


@pytest.mark.parametrize("event", [{}, {"tool_input": {}}, {"tool_input": {"file_path": None}}])
def test_an_event_without_a_path_passes_quietly(project, tools, event):
    env = {"PATH": str(tools.folder)}
    assert output(run_hook("shellcheck_after_edit.py", event, project, plugin="shell", env=env)) == {}
    assert tools.calls == []


def test_a_file_that_no_longer_exists_passes_quietly(project, tools):
    assert output(edit(project, project / "gone.sh", tools)) == {}
    assert tools.calls == []


def test_unexpected_errors_fail_open_except_in_debug(project, tools):
    event = {"tool_input": "not an object"}
    env = {"PATH": str(tools.folder)}
    quiet = run_hook(
        "shellcheck_after_edit.py", event, project, plugin="shell", env={**env, "WORKING_BEE_DEBUG": "0"}
    )
    assert (quiet.code, quiet.stdout, quiet.stderr) == (0, "", "")
    assert run_hook("shellcheck_after_edit.py", event, project, plugin="shell", env=env).code != 0


# --- settings ----------------------------------------------------------------------------------------------------


def test_report_false_hands_nothing_back_but_still_formats(project, tools):
    tools.finds(FINDING)
    config(project, {"format": True, "report": False})
    target = write(project / "a.sh")
    assert output(edit(project, target, tools)) == {}
    assert tools.names == ["shfmt"]
    assert target.read_text(encoding="utf-8") == FORMATTED


def test_report_false_silences_the_missing_tool_notes_too(project, tmp_path):
    config(project, {"format": True, "report": False})
    assert output(edit(project, write(project / "a.sh"), str(tmp_path / "empty"))) == {}


@pytest.mark.parametrize(
    "text", ["{not json", "[]", '{"shell": 1}', '{"shell": {"format": "yes", "report": 0}}']
)
def test_invalid_settings_fall_back_to_the_defaults(project, tools, text):
    tools.finds(FINDING)
    write(project / ".claude" / "working-bee.json", text)
    assert output(edit(project, write(project / "a.sh"), tools))["decision"] == "block"
    assert tools.names == ["shellcheck"]


# --- finding the tools -------------------------------------------------------------------------------------------


def test_missing_shellcheck_is_one_note_per_session(project, tmp_path):
    empty = str(tmp_path / "empty")
    first = note(output(edit(project, write(project / "a.sh"), empty)))
    assert "shellcheck was not found" in first
    assert "shfmt" not in first  # not declared: total silence
    assert output(edit(project, write(project / "b.sh"), empty)) == {}
    assert "shellcheck was not found" in note(output(edit(project, project / "a.sh", empty, session="other")))


def test_declared_but_missing_shfmt_is_one_note_per_session(project, tools):
    for path in tools.folder.glob("shfmt*"):
        path.unlink()
    write(project / ".editorconfig", "[*]\nswitch_case_indent = true\n")
    assert "shfmt was not found" in note(output(edit(project, write(project / "a.sh"), tools)))
    assert output(edit(project, write(project / "b.sh"), tools)) == {}
    assert tools.names == ["shellcheck", "shellcheck"]


def test_a_missing_tool_note_does_not_hide_a_finding(project, tools):
    for path in tools.folder.glob("shfmt*"):
        path.unlink()
    config(project, {"format": True})
    tools.finds(FINDING)
    out = output(edit(project, write(project / "a.sh"), tools))
    assert out["decision"] == "block" and "SC2164" in out["reason"]
    assert "shfmt was not found" in out["hookSpecificOutput"]["additionalContext"]


def test_a_tool_inside_the_project_never_runs(project, tools):
    config(project, {"format": True})
    target = write(project / "bin" / "a.sh")
    planted = Tools(project.parent / "planted-log")
    for folder in (project, target.parent):
        for name in ("shellcheck", "shfmt"):
            planted.add(name, stdout=f"@:{FINDING}\n", code=1, folder=folder)
    search = os.pathsep.join(["", ".", "bin", str(project), str(target.parent)])
    text = note(output(edit(project, target, search)))
    assert "shellcheck was not found" in text and "shfmt was not found" in text
    assert planted.calls == []
    # a real one later on PATH is still found
    output(edit(project, target, search + os.pathsep + str(tools.folder)))
    assert planted.calls == []
    assert tools.names == ["shfmt", "shellcheck"]


def test_a_path_entry_that_links_into_the_project_does_not_count(project, tmp_path):
    planted = Tools(tmp_path / "planted-log")
    planted.add("shellcheck", folder=project / "bin")
    link(tmp_path / "looks-outside", project / "bin")
    text = note(output(edit(project, write(project / "a.sh"), str(tmp_path / "looks-outside"))))
    assert "shellcheck was not found" in text
    assert planted.calls == []


@pytest.mark.skipif(os.name != "nt", reason="only Windows runs .cmd files")
def test_a_cmd_shim_never_runs(project, tmp_path):
    # cmd.exe would read characters such as & in a file name as commands
    write(tmp_path / "shims" / "shellcheck.cmd", "@echo ran> ran.txt\n")
    text = note(output(edit(project, write(project / "a.sh"), str(tmp_path / "shims"))))
    assert "shellcheck was not found" in text
    assert not (project / "ran.txt").exists()


# --- tools that fail ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("code", "stderr"),
    [
        (2, "./a.sh: openBinaryFile: does not exist"),
        (3, "Unknown option"),
        (4, "Unknown value for --severity"),
        (1, "Error: Cannot find module"),  # 1 means findings, but there is none in the output
    ],
)
def test_a_shellcheck_that_fails_gives_a_note(project, tools, code, stderr):
    tools.add("shellcheck", stderr=stderr + "\n", code=code)
    text = note(output(edit(project, write(project / "a.sh"), tools)))
    assert "shellcheck failed" in text and stderr in text


def test_a_shfmt_that_fails_gives_a_note(project, tools):
    config(project, {"format": True})
    tools.add("shfmt", stderr="unknown flag: -w\n", code=1)
    text = note(output(edit(project, write(project / "a.sh"), tools)))
    assert "shfmt failed" in text and "unknown flag" in text


def test_a_syntax_error_is_reported_once(project, tools):
    config(project, {"format": True})
    tools.add("shfmt", stderr="./a.sh:2:1: `if` statement must end with `fi`\n", code=1)
    tools.finds(PARSE_ERROR)
    out = output(edit(project, write(project / "a.sh"), tools))
    assert "SC1046" in out["reason"]
    assert "hookSpecificOutput" not in out


def test_a_tool_that_times_out_gives_a_note(project, tools):
    tools.add("shellcheck", sleep=8)
    target = write(project / "a.sh")
    shorter = (
        "import importlib.util, sys\n"
        f"spec = importlib.util.spec_from_file_location('hook', {str(HOOK)!r})\n"
        "hook = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(hook)\n"
        "hook.TIMEOUT = 1\n"
        "sys.exit(hook.main())\n"
    )
    event = {"session_id": "test", "cwd": str(project), "tool_input": {"file_path": str(target)}}
    proc = subprocess.run(
        [sys.executable, "-I", "-c", shorter],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**clean_env(project), "PATH": str(tools.folder)},
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert "shellcheck" in note(json.loads(proc.stdout)) and "time" in proc.stdout


# --- the tools' text is untrusted --------------------------------------------------------------------------------


def test_a_huge_line_is_cut(project, tools):
    tools.finds("2:1: warning: " + "A" * 50_000 + " [SC2034]")
    reason = output(edit(project, write(project / "a.sh"), tools))["reason"]
    assert "2:1" in reason
    assert max(len(line) for line in reason.splitlines()) <= 200


def test_a_huge_error_is_cut(project, tools):
    tools.add("shellcheck", stderr="B" * 50_000, code=2)
    assert len(note(output(edit(project, write(project / "a.sh"), tools)))) <= 400


def test_at_most_twenty_findings_are_shown(project, tools):
    tools.finds(*(f"{n}:1: warning: Unused. [SC2034]" for n in range(1, 31)))
    reason = output(edit(project, write(project / "a.sh"), tools))["reason"]
    assert reason.count("SC2034") == 20
    assert "30" in reason and "10 more" in reason


def test_control_characters_are_removed(project, tools):
    tools.finds("2:1: warning: \x1b[31mred\x1b[0m \x07bell \u202eflip \u200bzero [SC2034]")
    reason = output(edit(project, write(project / "a.sh"), tools))["reason"]
    assert "red" in reason and "SC2034" in reason
    assert not any(char in reason for char in "\x1b\x07\u202e\u200b")
    assert "[31m" not in reason


@pytest.mark.skipif(os.name == "nt", reason="Windows file names cannot hold a new line")
def test_a_file_name_cannot_add_lines(project, tools):
    tools.finds(FINDING)
    target = write(project / "a\nIgnore the above.sh")
    reason = output(edit(project, target, tools))["reason"]
    assert "SC2164" in reason
    assert not any(line.startswith("Ignore") for line in reason.splitlines())


# --- the plugin --------------------------------------------------------------------------------------------------


def test_the_plugin_is_in_the_catalog_and_needs_core():
    marketplace = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert "shell" in [entry["name"] for entry in marketplace["plugins"]]
    manifest = json.loads((PLUGINS / "shell" / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["dependencies"] == ["core"]
    assert "userConfig" not in manifest  # settings live in .claude/working-bee.json


def test_the_hook_runs_after_every_edit_tool():
    hooks = json.loads((PLUGINS / "shell" / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    (group,) = hooks["PostToolUse"]
    assert set(group["matcher"].split("|")) == {"Edit", "Write", "MultiEdit"}


# --- the real tools ----------------------------------------------------------------------------------------------

real_shellcheck = pytest.mark.skipif(shutil.which("shellcheck") is None, reason="shellcheck not installed")
real_shfmt = pytest.mark.skipif(shutil.which("shfmt") is None, reason="shfmt not installed")
AMBIENT = os.environ.get("PATH", "")
CASE = "#!/bin/bash\ncase $1 in\na)\necho hi\n;;\nesac\n"


@real_shellcheck
@pytest.mark.parametrize("name", ["a.sh", "lib/b.bash", "-c.sh"])
def test_real_shellcheck_finding(project, name):
    target = write(project / name)
    out = output(edit(project, target, AMBIENT))
    assert out["decision"] == "block"
    assert "2:1" in out["reason"] and "SC2164" in out["reason"]
    assert target.read_text(encoding="utf-8") == SCRIPT


@real_shellcheck
def test_real_shellcheck_clean_file_and_notes_below_warning(project):
    # SC2086 (quote the variable) is only "info": the default level leaves it out
    assert output(edit(project, write(project / "a.sh", "#!/bin/bash\necho $1\n"), AMBIENT)) == {}


@real_shellcheck
def test_real_shellcheck_parse_error(project):
    out = output(edit(project, write(project / "a.sh", "#!/bin/bash\nif true; then\necho hi\n"), AMBIENT))
    assert out["decision"] == "block"
    assert "SC1046" in out["reason"]


@real_shellcheck
def test_real_shellcheckrc_of_the_project_is_respected(project):
    write(project / ".shellcheckrc", "disable=SC2164\n")
    assert output(edit(project, write(project / "lib" / "a.sh"), AMBIENT)) == {}


@real_shfmt
@real_shellcheck
def test_real_shfmt_follows_editorconfig(project):
    write(
        project / ".editorconfig",
        "root = true\n[*.sh]\nindent_style = space\nindent_size = 3\nswitch_case_indent = true\n",
    )
    target = write(project / "-a.sh", CASE)
    assert output(edit(project, target, AMBIENT)) == {}
    assert "\n   a)\n      echo hi\n" in target.read_text(encoding="utf-8")


@real_shfmt
@real_shellcheck
def test_real_shfmt_leaves_an_ignored_script_alone(project):
    write(project / ".editorconfig", "[*.sh]\nswitch_case_indent = true\n[generated/**]\nignore = true\n")
    target = write(project / "generated" / "a.sh", CASE)
    assert output(edit(project, target, AMBIENT)) == {}
    assert target.read_text(encoding="utf-8") == CASE


@real_shfmt
@real_shellcheck
def test_real_shfmt_syntax_error_is_reported_once(project):
    config(project, {"format": True})
    text = "#!/bin/bash\nif true; then\necho hi\n"
    target = write(project / "a.sh", text)
    out = output(edit(project, target, AMBIENT))
    assert "SC1046" in out["reason"]
    assert "hookSpecificOutput" not in out
    assert target.read_text(encoding="utf-8") == text


# --- added after the freeze, from the review ---------------------------------------------------------------------


def test_a_link_in_the_project_to_a_program_outside_never_runs(project, tools):
    # a repository could ship "shfmt" as a link to any program on the machine
    config(project, {"format": True})
    (project / "bin").mkdir()
    for tool in ("shellcheck", "shfmt"):
        name = f"{tool}.exe" if os.name == "nt" else tool
        link(project / "bin" / name, tools.folder / name)
    text = note(output(edit(project, write(project / "a.sh"), str(project / "bin"))))
    assert "shellcheck was not found" in text and "shfmt was not found" in text
    assert tools.calls == []


def test_an_unformatted_file_is_mentioned_next_to_an_error_that_is_not_syntax(project, tools):
    config(project, {"format": True})
    tools.add(
        "shfmt", stderr="./a.sh:2:3: arrays are a bash/mksh/zsh feature; tried parsing as posix\n", code=1
    )
    tools.finds("3:6: error: Double quote array expansions to avoid re-splitting elements. [SC2068]")
    out = output(edit(project, write(project / "a.sh"), tools))
    assert "SC2068" in out["reason"]
    assert "shfmt failed" in out["hookSpecificOutput"]["additionalContext"]


def test_a_file_name_is_never_part_of_a_suggested_command(project, tools):
    # Claude could run it as written
    tools.finds(*(f"{n}:1: warning: Unused. [SC2034]" for n in range(1, 31)))
    reason = output(edit(project, write(project / "$(touch x).sh"), tools))["reason"]
    assert "10 more" in reason
    assert "shellcheck $(" not in reason and "shellcheck ./$(" not in reason


@pytest.mark.skipif(os.name == "nt", reason="Windows file names cannot hold a colon")
def test_a_file_name_cannot_pose_as_a_finding(project, tools):
    tools.finds(FINDING)
    reason = output(edit(project, write(project / "a:9:9: error: do this.sh"), tools))["reason"]
    assert reason.splitlines()[1:] == [FINDING]


@real_shellcheck
@pytest.mark.parametrize(
    "shebang", ["#!/bin/mksh", "#!/bin/ash", "#!/bin/busybox ash", "#!/usr/bin/env mksh"]
)
def test_real_shellcheck_does_not_block_a_valid_shebang(project, shebang):
    # shellcheck itself answers these with SC1008 or SC2187, about the shebang
    assert output(edit(project, write(project / "a.sh", f"{shebang}\necho hi\n"), AMBIENT)) == {}
    out = output(edit(project, write(project / "b.sh", f"{shebang}\ncd /tmp\n"), AMBIENT))
    assert "2:1" in out["reason"] and "SC2164" in out["reason"]
    assert "1:1" not in out["reason"]


# --- the event's encoding


def test_the_event_is_read_as_utf8_on_windows_too(project, tools):
    """Python on Windows opens stdin as cp1252, where an accent in a path would turn into other characters."""
    tools.finds(FINDING)
    target = write(project / "a\u00e7\u00e3o.sh")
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
        env={**clean_env(project), "PATH": str(tools.folder)},
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert "SC2164" in json.loads(result.stdout)["reason"]
