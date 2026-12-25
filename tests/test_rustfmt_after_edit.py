"""rust rustfmt_after_edit: format the edited Rust file and only that one. And what /rust:test promises.

Most tests use a fake rustfmt, written at test time, that logs how it was called and exits with the real tool's
codes. The ones marked ``[real]`` or named ``real`` run the rustfmt on PATH and skip when there is none.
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

RUST = PLUGINS / "rust"
HOOK = RUST / "hooks" / "rustfmt_after_edit.py"
REAL = shutil.which("rustfmt")

MESSY = b"fn  main( ) {}\n"
CLEAN = b"fn main() {}\n"
ASYNC = b"async fn  main( ) {}\n"  # a syntax error in edition 2015
ASYNC_CLEAN = b"async fn main() {}\n"
BROKEN = b"fn main() {\n    let x = ;\n}\n"  # rustfmt: 2:13: expected expression, found `;`
PACKAGE = '[package]\nname = "demo"\nversion = "0.1.0"\n'
OLD = 1_000_000_000_000_000_000  # a modification time no write would leave behind

# Like rustfmt on stdin: formatted text on stdout, always with LF; a syntax error is exit 1, position on stderr.
FORMATS = r"""
text = source.replace(b"\r\n", b"\n")
edition = args[args.index("--edition") + 1] if "--edition" in args else "2015"
if b"let x = ;" in text:
    sys.stderr.write("error: expected expression, found `;`\n --> <stdin>:2:13\n  |\n2 |     let x = ;\n")
    sys.exit(1)
if b"async fn" in text and edition == "2015":
    sys.stderr.write("error[E0670]: `async fn` is not permitted in Rust 2015\n --> <stdin>:1:1\n")
    sys.exit(1)
sys.stdout.buffer.write(text.replace(b"fn  main( )", b"fn main()"))
"""


def fake_rustfmt(folder: Path, body: str = FORMATS) -> Path:
    """Put a rustfmt that runs ``body`` in ``folder``; it appends each call to ``calls.jsonl`` there."""
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "fake_rustfmt.py"
    script.write_text(
        "import json, os, sys, time\n"
        "args = sys.argv[1:]\n"
        "call = {'args': args, 'cwd': os.getcwd(), 'auto_install': os.environ.get('RUSTUP_AUTO_INSTALL')}\n"
        f"with open({str(folder / 'calls.jsonl')!r}, 'a') as log:\n"
        "    log.write(json.dumps(call) + '\\n')\n"
        "source = sys.stdin.buffer.read()\n" + body,
        encoding="utf-8",
    )
    if os.name == "nt":
        (folder / "rustfmt.cmd").write_text(f'@"{sys.executable}" -I "{script}" %*\n', encoding="utf-8")
    else:
        (folder / "rustfmt").write_text(f'#!/bin/sh\nexec "{sys.executable}" -I "{script}" "$@"\n')
        (folder / "rustfmt").chmod(0o755)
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
    return run_hook("rustfmt_after_edit.py", event, project, plugin="rust", env=env)


def output(result) -> dict:
    assert result.code == 0, result.stderr
    return json.loads(result.stdout) if result.stdout.strip() else {}


def note(out: dict) -> str:
    assert "decision" not in out, out
    return out["hookSpecificOutput"]["additionalContext"]


def write(path: Path, source: bytes | str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(source.encode() if isinstance(source, str) else source)
    os.utime(path, ns=(OLD, OLD))
    return path


def untouched(path: Path, source: bytes) -> bool:
    return path.read_bytes() == source and path.stat().st_mtime_ns == OLD


def config(project: Path, settings: dict) -> None:
    write(project / ".claude" / "working-bee.json", json.dumps({"rust": settings}))


@pytest.fixture
def project(tmp_path: Path) -> Path:
    path = tmp_path / "project"
    write(path / "Cargo.toml", PACKAGE + 'edition = "2021"\n')
    return path


@pytest.fixture
def fake(tmp_path: Path) -> Path:
    return fake_rustfmt(tmp_path / "bin")


@pytest.fixture
def real() -> Path:
    if REAL is None:
        pytest.skip("rustfmt not installed")
    return Path(REAL).parent


@pytest.fixture(params=["fake", "real"])
def rustfmt(request) -> Path:
    """The folder of a fake rustfmt, then of the real one."""
    return request.getfixturevalue(request.param)


# --- formatting


@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
def test_edited_file_is_formatted(project, rustfmt, tool):
    target = write(project / "src" / "main.rs", MESSY)
    assert output(edit(project, target, rustfmt, tool)) == {}
    assert target.read_bytes() == CLEAN


def test_child_modules_are_left_alone(project, rustfmt):
    parent = write(project / "src" / "main.rs", b"mod child;\n" + MESSY)
    child = write(project / "src" / "child.rs", MESSY)
    assert output(edit(project, parent, rustfmt)) == {}
    assert parent.read_bytes() == b"mod child;\n" + CLEAN
    assert untouched(child, MESSY)


def test_relative_path_is_resolved_from_the_project(project, fake):
    target = write(project / "src" / "main.rs", MESSY)
    assert output(edit(project, "src/main.rs", fake)) == {}
    assert target.read_bytes() == CLEAN


def test_rustfmt_runs_in_the_folder_of_the_file(project, fake):
    target = write(project / "src" / "net" / "main.rs", MESSY)
    output(edit(project, target, fake))
    assert [Path(call["cwd"]).resolve() for call in calls(fake)] == [target.parent.resolve()]


def test_options_in_a_parent_folder_apply(project, real):
    write(project / "rustfmt.toml", "hard_tabs = true\n")
    target = write(project / "src" / "net" / "main.rs", b"fn main() {\n    run();\n}\n")
    assert output(edit(project, target, real)) == {}
    assert target.read_bytes() == b"fn main() {\n\trun();\n}\n"


def test_formatted_file_is_not_written(project, rustfmt):
    target = write(project / "src" / "main.rs", CLEAN)
    assert output(edit(project, target, rustfmt)) == {}
    assert untouched(target, CLEAN)


@pytest.mark.parametrize("source", [b"", b"\n\n"])
def test_blank_file_is_left_alone(project, rustfmt, source):
    # rustfmt turns an empty file into a single line break
    target = write(project / "src" / "lib.rs", source)
    assert output(edit(project, target, rustfmt)) == {}
    assert untouched(target, source)


def test_crlf_is_kept(project, rustfmt):
    source = b"mod child;\r\n" + MESSY.replace(b"\n", b"\r\n")
    target = write(project / "src" / "main.rs", source)
    assert output(edit(project, target, rustfmt)) == {}
    assert target.read_bytes() == b"mod child;\r\n" + CLEAN.replace(b"\n", b"\r\n")


def test_formatted_crlf_file_is_not_written(project, rustfmt):
    source = b"mod child;\r\n" + CLEAN.replace(b"\n", b"\r\n")
    target = write(project / "src" / "main.rs", source)
    assert output(edit(project, target, rustfmt)) == {}
    assert untouched(target, source)


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_mixed_line_endings_follow_the_majority(project, fake, ending):
    other = b"\r\n" if ending == b"\n" else b"\n"
    target = write(
        project / "src" / "main.rs", b"mod a;" + other + b"mod b;" + ending + b"fn  main( ) {}" + ending
    )
    assert output(edit(project, target, fake)) == {}
    assert target.read_bytes() == ending.join([b"mod a;", b"mod b;", b"fn main() {}", b""])


def test_file_name_that_looks_like_an_option(project, rustfmt):
    target = write(project / "src" / "--check.rs", MESSY)
    assert output(edit(project, target, rustfmt)) == {}
    assert target.read_bytes() == CLEAN


def test_only_the_edition_reaches_the_command_line(project, fake):
    output(edit(project, write(project / "src" / "--check.rs", MESSY), fake))
    assert [call["args"] for call in calls(fake)] == [["--edition", "2021"]]


def test_a_change_made_while_rustfmt_runs_is_not_overwritten(project, tmp_path):
    newer = "fn other() {}\n"
    body = f"open('main.rs', 'w', newline='').write({newer!r})\n" + FORMATS
    target = write(project / "src" / "main.rs", MESSY)
    assert output(edit(project, target, fake_rustfmt(tmp_path / "bin", body))) == {}
    assert target.read_bytes() == newer.encode()


# --- the edition


def used_edition(project: Path, fake: Path, target: Path) -> str:
    assert output(edit(project, target, fake)) == {}
    ((flag, edition),) = [call["args"] for call in calls(fake)]
    assert flag == "--edition"
    return edition


def test_async_fn_is_formatted_in_edition_2021(project, rustfmt):
    target = write(project / "src" / "main.rs", ASYNC)
    assert output(edit(project, target, rustfmt)) == {}
    assert target.read_bytes() == ASYNC_CLEAN


@pytest.mark.parametrize("inherits", ["edition.workspace = true", "edition = { workspace = true }"])
def test_the_workspace_edition_is_used(project, rustfmt, inherits):
    write(
        project / "Cargo.toml",
        '[workspace]\nmembers = ["crates/*"]\n\n[workspace.package]\nedition = "2021"\n',
    )
    write(project / "crates" / "app" / "Cargo.toml", f"{PACKAGE}{inherits}\n")
    target = write(project / "crates" / "app" / "src" / "main.rs", ASYNC)
    assert output(edit(project, target, rustfmt)) == {}
    assert target.read_bytes() == ASYNC_CLEAN


@pytest.mark.parametrize(
    ("manifest", "expected"),
    [
        (PACKAGE + 'edition = "2018"\n', "2018"),
        (PACKAGE + "edition = '2024' # newest\n", "2024"),
        ('package.name = "demo"\npackage.edition = "2021"\n', "2021"),
        ("[ package ]\r\nname = 'demo'\r\nedition = '2021'\r\n", "2021"),
        (PACKAGE, "2015"),  # what Cargo assumes
        (PACKAGE + '# edition = "2021"\n', "2015"),
        (PACKAGE + '\n[[bin]]\nname = "x"\nedition = "2021"\n', "2015"),
        (PACKAGE + '\n[package.metadata.tool]\nedition = "2021"\n', "2015"),
        (PACKAGE + 'description = """\n[dependencies]\n"""\nedition = "2021"\n', "2021"),
        ('[workspace.package]\nedition = "2018"\n\n' + PACKAGE + 'edition = "2021"\n', "2021"),
        ('[workspace.package]\nedition = "2018"\n\n' + PACKAGE + "edition.workspace = true\n", "2018"),
        ('[workspace]\n\n[workspace.package]\nedition = "2021"\n', "2021"),  # a file outside every member
    ],
)
def test_edition_read_from_the_manifest(project, fake, manifest, expected):
    write(project / "Cargo.toml", manifest)
    assert used_edition(project, fake, write(project / "src" / "main.rs", MESSY)) == expected


def test_the_workspace_may_be_above_the_project(project, fake):
    # Claude Code was opened in one crate of a bigger repository; Cargo looks up the same way
    write(project.parent / "Cargo.toml", '[workspace]\n[workspace.package]\nedition = "2021"\n')
    write(project / "Cargo.toml", PACKAGE + "edition.workspace = true\n")
    assert used_edition(project, fake, write(project / "src" / "main.rs", MESSY)) == "2021"


def test_the_nearest_manifest_wins(project, fake):
    write(project / "tools" / "Cargo.toml", PACKAGE + 'edition = "2018"\n')
    assert used_edition(project, fake, write(project / "tools" / "src" / "main.rs", MESSY)) == "2018"


@pytest.mark.parametrize("value", ["edition.workspace = true", 'edition = "--help"', "edition = 2021"])
def test_an_edition_that_cannot_be_read_gives_one_note(project, fake, tmp_path, value):
    # guessing would report syntax errors that are not there
    write(project / "Cargo.toml", f"{PACKAGE}{value}\n")
    first, second = write(project / "src" / "a.rs", MESSY), write(project / "src" / "b.rs", MESSY)
    data = {"CLAUDE_PLUGIN_DATA": str(tmp_path / "data")}
    assert "edition" in note(output(edit(project, first, fake, **data)))
    assert output(edit(project, second, fake, **data)) == {}
    assert calls(fake) == []
    assert untouched(first, MESSY) and untouched(second, MESSY)


@pytest.mark.parametrize("above", [False, True], ids=["nowhere", "above-the-project"])
def test_without_a_manifest_nothing_runs(project, fake, above):
    (project / "Cargo.toml").unlink()
    if above:
        write(project.parent / "Cargo.toml", PACKAGE)
    target = write(project / "src" / "main.rs", MESSY)
    assert output(edit(project, target, fake)) == {}
    assert calls(fake) == []
    assert untouched(target, MESSY)


# --- syntax errors


def test_syntax_error_goes_back_with_its_line(project, rustfmt):
    target = write(project / "src" / "main.rs", BROKEN)
    out = output(edit(project, target, rustfmt))
    assert out["decision"] == "block"
    assert "expected expression" in out["reason"] and "src/main.rs:2:13" in out["reason"]
    assert "rustfmt" in out["reason"] and "<stdin>" not in out["reason"]
    assert untouched(target, BROKEN)


def test_real_unterminated_string_goes_back(project, real):
    source = b'fn main() {\n    let x = "abc;\n}\n'  # rustfmt exits 101 for this one, as when it crashes
    target = write(project / "src" / "main.rs", source)
    out = output(edit(project, target, real))
    assert out["decision"] == "block"
    assert "src/main.rs:2:13" in out["reason"]
    assert untouched(target, source)


# --- settings


def test_format_off_leaves_the_file_and_still_reports_syntax_errors(project, fake):
    config(project, {"format": False})
    messy = write(project / "src" / "messy.rs", MESSY)
    assert output(edit(project, messy, fake)) == {}
    assert untouched(messy, MESSY)
    broken = write(project / "src" / "broken.rs", BROKEN)
    assert output(edit(project, broken, fake))["decision"] == "block"


def test_report_off_formats_and_hands_nothing_back(project, fake, tmp_path):
    config(project, {"report": False})
    messy = write(project / "src" / "messy.rs", MESSY)
    assert output(edit(project, messy, fake)) == {}
    assert messy.read_bytes() == CLEAN
    broken = write(project / "src" / "broken.rs", BROKEN)
    assert output(edit(project, broken, fake)) == {}
    crashing = fake_rustfmt(tmp_path / "crashing", "sys.exit(101)\n")
    assert output(edit(project, broken, crashing)) == {}
    assert output(edit(project, broken, tmp_path / "no-such-folder")) == {}
    write(project / "rust-toolchain.toml", '[toolchain]\npath = "tools"\n')
    assert output(edit(project, broken, fake)) == {}


def test_both_off_runs_nothing(project, fake):
    config(project, {"format": False, "report": False})
    target = write(project / "src" / "main.rs", MESSY)
    assert output(edit(project, target, fake)) == {}
    assert untouched(target, MESSY)
    assert calls(fake) == []


@pytest.mark.parametrize("content", ["{not json", "[]", '{"rust": []}', '{"rust": {"format": "no"}}'])
def test_invalid_settings_fall_back_to_the_defaults(project, fake, content):
    write(project / ".claude" / "working-bee.json", content)
    target = write(project / "src" / "main.rs", MESSY)
    assert output(edit(project, target, fake)) == {}
    assert target.read_bytes() == CLEAN


# --- finding rustfmt


def edit_two(project: Path, bin_dir: Path, tmp_path: Path, **env: str) -> tuple[dict, dict]:
    """Edit two files in one session; both must come out as they were."""
    data = {"CLAUDE_PLUGIN_DATA": str(tmp_path / "data"), **env}
    first, second = write(project / "src" / "a.rs", MESSY), write(project / "src" / "b.rs", MESSY)
    outs = output(edit(project, first, bin_dir, **data)), output(edit(project, second, bin_dir, **data))
    assert untouched(first, MESSY) and untouched(second, MESSY)
    return outs


def test_missing_rustfmt_is_reported_once_per_session(project, tmp_path):
    first, second = edit_two(project, tmp_path / "no-such-folder", tmp_path)
    assert "rustfmt was not found" in note(first)
    assert second == {}


@pytest.mark.parametrize(
    "message",
    [
        "error: 'rustfmt' is not installed for the toolchain '1.80.0-x86_64-unknown-linux-gnu'.\n"
        "To install, run `rustup component add rustfmt`\n",
        "error: toolchain '1.80.0-x86_64-unknown-linux-gnu' is not installed\n"
        "help: run `rustup toolchain install` to install it\n",
    ],
    ids=["component", "toolchain"],
)
def test_missing_component_or_toolchain_is_reported_once_per_session(project, tmp_path, message):
    folder = fake_rustfmt(tmp_path / "bin", f"sys.stderr.write({message!r}); sys.exit(1)\n")
    first, second = edit_two(project, folder, tmp_path)
    assert "is not installed" in note(first)
    assert second == {}


def test_real_rustup_does_not_download_a_missing_toolchain(project, real, tmp_path):
    if not (shutil.which("rustup", path=str(real))):
        pytest.skip("this rustfmt does not come from rustup")
    write(project / "rust-toolchain.toml", '[toolchain]\nchannel = "1.0.1"\n')
    # if it tried anyway, there is no server to download from
    first, second = edit_two(project, real, tmp_path, RUSTUP_DIST_SERVER="http://127.0.0.1:9")
    assert "is not installed" in note(first)
    assert second == {}


@pytest.mark.parametrize("before", [None, "1"])
def test_rustup_is_told_not_to_download(project, fake, before):
    env = {} if before is None else {"RUSTUP_AUTO_INSTALL": before}
    output(edit(project, write(project / "src" / "main.rs", MESSY), fake, **env))
    assert [call["auto_install"] for call in calls(fake)] == ["0"]


@pytest.mark.parametrize("name", ["rust-toolchain", "rust-toolchain.toml"])
@pytest.mark.parametrize(
    "content",
    [
        '[toolchain]\npath = "tools/rust"\n',
        "[toolchain]\r\npath='tools/rust'\r\n",
        '[toolchain]\n"path" = "tools"\n',
        '[toolchain]\n"pa\\u0074h" = "tools"\n',
        'toolchain = { path = "tools" }\n',
        'toolchain.path = "tools"\n',
        "tools/rust\n",  # a path where the old format has a name
    ],
    ids=["plain", "crlf", "quoted", "escaped", "inline", "dotted", "bare"],
)
def test_a_toolchain_from_a_path_never_starts(project, fake, tmp_path, name, content):
    write(project / name, content)
    first, second = edit_two(project, fake, tmp_path)
    assert name in note(first)
    assert second == {}
    assert calls(fake) == []


@pytest.mark.parametrize("folder", ["project/src", "."], ids=["beside-the-file", "above-the-project"])
def test_a_toolchain_path_counts_in_every_parent_folder(project, fake, tmp_path, folder):
    # rustup searches up to the root of the disk, and the project may be a folder of the cloned repository
    write(tmp_path / folder / "rust-toolchain.toml", '[toolchain]\npath = "tools"\n')
    first, second = edit_two(project, fake, tmp_path)
    assert "rust-toolchain.toml" in note(first)
    assert second == {}
    assert calls(fake) == []


@pytest.mark.parametrize(
    ("name", "content"),
    [
        ("rust-toolchain", "stable\n"),
        ("rust-toolchain", "nightly-2026-11-01"),
        ("rust-toolchain.toml", '[toolchain]\nchannel = "1.80"\ncomponents = [\n  "rustfmt",\n]\n'),
        ("rust-toolchain.toml", '[toolchain]\n# path = "/opt/rust"\nchannel = "stable"\n'),
    ],
)
def test_a_toolchain_from_a_channel_is_fine(project, fake, name, content):
    write(project / name, content)
    target = write(project / "src" / "main.rs", MESSY)
    assert output(edit(project, target, fake)) == {}
    assert target.read_bytes() == CLEAN


@pytest.mark.parametrize("case", ["nothing", "current", "relative", "inside"])
def test_a_rustfmt_planted_in_the_project_never_runs(project, case):
    path = {"nothing": "", "current": os.curdir, "relative": "src", "inside": str(project / "src")}[case]
    fake_rustfmt(project)  # the hook's working directory
    fake_rustfmt(project / "src")  # the edited file's folder
    target = write(project / "src" / "main.rs", MESSY)
    assert "rustfmt was not found" in note(output(edit(project, target, path)))
    assert calls(project) == calls(project / "src") == []
    assert untouched(target, MESSY)


@pytest.mark.parametrize("path", ["", os.curdir, "tools"])
def test_relative_path_entries_never_run(project, tmp_path, path):
    # outside the project, so only the rule about relative entries can stop them
    folder = fake_rustfmt(tmp_path / "elsewhere")
    fake_rustfmt(folder / "tools")
    target = write(project / "src" / "main.rs", MESSY)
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
    assert "rustfmt was not found" in note(json.loads(proc.stdout))
    assert calls(folder) == calls(folder / "tools") == []


def test_a_planted_rustfmt_does_not_hide_the_real_one(project, fake):
    fake_rustfmt(project / "src")
    target = write(project / "src" / "main.rs", MESSY)
    path = os.pathsep.join([os.curdir, str(project / "src"), str(fake)])
    assert output(edit(project, target, path)) == {}
    assert target.read_bytes() == CLEAN
    assert calls(project / "src") == [] and len(calls(fake)) == 1


def symlink(link: Path, target: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("this account cannot create symbolic links")


def test_a_link_to_a_rustfmt_inside_the_project_never_runs(project, tmp_path):
    name = "rustfmt.cmd" if os.name == "nt" else "rustfmt"
    planted = fake_rustfmt(project / "tools")
    symlink(tmp_path / "links" / name, planted / name)
    target = write(project / "src" / "main.rs", MESSY)
    assert "rustfmt was not found" in note(output(edit(project, target, tmp_path / "links")))
    assert calls(planted) == []


def test_a_link_inside_the_project_to_an_outside_tool_never_runs(project, fake):
    name = "rustfmt.cmd" if os.name == "nt" else "rustfmt"
    symlink(project / "tools" / name, fake / name)
    target = write(project / "src" / "main.rs", MESSY)
    assert "rustfmt was not found" in note(output(edit(project, target, project / "tools")))
    assert calls(fake) == []


# --- a tool that fails, and what it prints


@pytest.mark.parametrize(
    "body",
    [
        "sys.stderr.write(\"thread 'main' panicked at src/lib.rs:12:3:\\nboom\\n\"); sys.exit(101)\n",
        "sys.stderr.write('Invalid value for `--edition`\\n'); sys.exit(1)\n",
        "sys.stderr.write('Could not parse TOML: TOML parse error at line 1, column 16\\n'); sys.exit(1)\n",
        "sys.stderr.write('error[internal]: left behind trailing whitespace\\n --> <stdin>:5:5\\n')\nsys.exit(1)\n",
        "sys.stdout.write('half a file'); sys.stderr.write('killed\\n'); sys.exit(1)\n",
        "sys.exit(0)\n",  # says it worked, returns nothing
    ],
    ids=["panic", "option", "config", "internal", "exit-1", "empty-output"],
)
def test_a_failing_rustfmt_gives_a_note_and_changes_nothing(project, tmp_path, body):
    target = write(project / "src" / "main.rs", MESSY)
    assert "rustfmt" in note(output(edit(project, target, fake_rustfmt(tmp_path / "bin", body))))
    assert untouched(target, MESSY)


def test_a_rustfmt_that_cannot_start_gives_a_note(project, tmp_path):
    name = "rustfmt.exe" if os.name == "nt" else "rustfmt"
    write(tmp_path / "bin" / name, b"\x00not a program").chmod(0o755)
    target = write(project / "src" / "main.rs", MESSY)
    assert "rustfmt" in note(output(edit(project, target, tmp_path / "bin")))
    assert untouched(target, MESSY)


def test_a_rustfmt_that_hangs_gives_a_note(project, tmp_path):
    # the same subprocess, with the hook's time limit cut to one second
    code = (
        "import runpy, sys\n"
        f"hook = runpy.run_path({str(HOOK)!r})\n"
        "assert hook['TIMEOUT'] <= 30\n"  # hooks.json gives the hook 60 seconds
        "hook['main'].__globals__['TIMEOUT'] = 1\n"
        "sys.exit(hook['main']())\n"
    )
    folder = fake_rustfmt(tmp_path / "bin", "time.sleep(5)\n" + FORMATS)
    target = write(project / "src" / "main.rs", MESSY)
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code],
        input=json.dumps({"session_id": "test", "tool_input": {"file_path": str(target)}}),
        capture_output=True,
        encoding="utf-8",
        env={**clean_env(project), "PATH": str(folder)},
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    assert "rustfmt" in note(json.loads(proc.stdout))
    assert untouched(target, MESSY)


def test_a_file_that_cannot_be_written_gives_a_note(project, fake):
    target = write(project / "src" / "main.rs", MESSY)
    target.chmod(0o444)
    if os.access(target, os.W_OK):
        pytest.skip("this account can write read-only files")
    assert "main.rs" in note(output(edit(project, target, fake)))
    assert untouched(target, MESSY)


@pytest.mark.parametrize(
    "prefix", ["error: bad\n --> <stdin>:1:1\n", "thread 'main' panicked: "], ids=["syntax-error", "crash"]
)
def test_text_from_rustfmt_is_cut_and_cleaned(project, tmp_path, prefix):
    body = (
        "line = '\\x1b[31m\\x07\\u202e' + 'A' * 200_000 + '\\n'\n"
        f"sys.stderr.buffer.write(({prefix!r} + line * 50).encode())\n"
        "sys.exit(1)\n"
    )
    target = write(project / "src" / "main.rs", MESSY)
    out = output(edit(project, target, fake_rustfmt(tmp_path / "bin", body)))
    text = out["reason"] if "decision" in out else note(out)
    assert ("decision" in out) == prefix.startswith("error")
    lines = text.split("\n")
    assert "rustfmt" in lines[0] and "AAA" not in lines[0]  # introduced before it is quoted
    assert 1 <= len([line for line in lines if "AAA" in line]) <= 20
    assert len(lines) <= 22
    assert max(map(len, lines)) <= 200
    assert not re.search(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]", text)


# --- nothing to do


@pytest.mark.parametrize("name", ["README.md", "Cargo.lock", "main.rs.txt", "main.py"])
def test_other_files_are_left_alone(project, fake, name):
    target = write(project / "src" / name, MESSY)
    assert output(edit(project, target, fake)) == {}
    assert untouched(target, MESSY)
    assert calls(fake) == []


def test_file_outside_the_project_is_left_alone(project, fake, tmp_path):
    write(tmp_path / "other" / "Cargo.toml", PACKAGE)
    outside = write(tmp_path / "other" / "main.rs", MESSY)
    assert output(edit(project, outside, fake)) == {}
    assert untouched(outside, MESSY)
    assert calls(fake) == []


def test_link_to_a_file_outside_the_project_is_left_alone(project, fake, tmp_path):
    outside = write(tmp_path / "elsewhere.rs", MESSY)
    symlink(project / "src" / "main.rs", outside)
    assert output(edit(project, project / "src" / "main.rs", fake)) == {}
    assert untouched(outside, MESSY)
    assert calls(fake) == []


@pytest.mark.parametrize("event", [{}, {"tool_input": {}}, {"tool_input": {"file_path": None}}])
def test_unexpected_input_passes_quietly(project, fake, event):
    result = run_hook("rustfmt_after_edit.py", event, project, plugin="rust", env={"PATH": str(fake)})
    assert output(result) == {}
    assert calls(fake) == []


def test_file_that_no_longer_exists_passes_quietly(project, fake):
    assert output(edit(project, project / "src" / "gone.rs", fake)) == {}
    assert calls(fake) == []


@pytest.mark.parametrize(("debug", "fails"), [("0", False), ("1", True)])
def test_unexpected_errors_fail_open_unless_debugging(project, debug, fails):
    assert HOOK.is_file()
    proc = subprocess.run(
        [sys.executable, "-I", str(HOOK)],
        input="not json",
        capture_output=True,
        encoding="utf-8",
        env={**clean_env(project), "WORKING_BEE_DEBUG": debug},
        timeout=30,
    )
    assert (proc.returncode != 0) == fails, proc.stderr
    assert proc.stdout == ""


# --- found in review, after the tests above were frozen


def test_text_outside_ascii_is_read_as_utf8(project, fake):
    # Windows gives a hook's stdin the encoding of the machine, and Claude Code sends UTF-8
    code = (
        "import io, runpy, sys\n"
        "sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding='cp1252')\n"
        f"sys.exit(runpy.run_path({str(HOOK)!r})['main']())\n"
    )
    target = write(project / "João" / "main.rs", MESSY)
    tool_input = {"file_path": str(target), "new_string": "\u201cquoted\u201d"}
    proc = subprocess.run(
        [sys.executable, "-I", "-c", code],
        input=json.dumps({"session_id": "test", "tool_input": tool_input}, ensure_ascii=False).encode(),
        capture_output=True,
        env={**clean_env(project), "PATH": str(fake)},
        timeout=30,
    )
    assert (proc.returncode, proc.stdout) == (0, b""), proc.stderr
    assert target.read_bytes() == CLEAN


@pytest.mark.parametrize("ending", [b"\n", b"\r\n"])
def test_byte_order_mark_is_kept(project, real, ending):
    # rustfmt drops it on stdin, but leaves a formatted file with one alone
    bom = b"\xef\xbb\xbf"
    clean = bom + b"mod child;" + ending + b"fn main() {}" + ending
    formatted = write(project / "src" / "main.rs", clean)
    assert output(edit(project, formatted, real)) == {}
    assert untouched(formatted, clean)
    messy = write(project / "src" / "lib.rs", clean.replace(b"fn main()", b"fn  main( )"))
    assert output(edit(project, messy, real)) == {}
    assert messy.read_bytes() == clean


def test_a_huge_toolchain_file_is_not_read(project, fake, tmp_path):
    write(project / "rust-toolchain", "#" * 1_000_000 + "\nstable\n")
    first, second = edit_two(project, fake, tmp_path)
    assert "rust-toolchain" in note(first)
    assert second == {}
    assert calls(fake) == []


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="no named pipes on this system")
@pytest.mark.parametrize("name", ["rust-toolchain.toml", "Cargo.toml"])
def test_a_pipe_is_not_read(project, fake, name):
    # reading one, or a link to /dev/zero, would never end
    write(project / "app" / "Cargo.toml", PACKAGE + "edition.workspace = true\n")
    (project / name).unlink(missing_ok=True)
    os.mkfifo(project / name)
    target = write(project / "app" / "src" / "main.rs", MESSY)
    assert name in note(output(edit(project, target, fake)))
    assert calls(fake) == []


@pytest.mark.parametrize(
    ("parent", "child"),
    [
        ("src/main.rs", "src/tables.rs"),
        ("src/lib.rs", "src/tables/mod.rs"),
        ("src/net/mod.rs", "src/net/tables.rs"),
        ("src/net.rs", "src/net/tables.rs"),
    ],
)
@pytest.mark.parametrize(
    "declaration",
    [
        "#[rustfmt::skip]\nmod tables;\n",
        "#[rustfmt::skip]\n#[allow(dead_code)]\npub(crate) mod tables;\n",
        "#[cfg_attr(rustfmt, rustfmt_skip)] pub mod tables;\n",
    ],
    ids=["plain", "with-another", "old-style"],
)
def test_a_module_the_parent_skips_is_not_formatted(project, fake, parent, child, declaration):
    # cargo fmt leaves it alone, and the attribute cannot be inside the file on stable Rust
    write(project / parent, declaration)
    target = write(project / child, MESSY)
    assert output(edit(project, target, fake)) == {}
    assert untouched(target, MESSY)
    write(target, BROKEN)
    assert output(edit(project, target, fake))["decision"] == "block"


@pytest.mark.parametrize(
    "declaration",
    [
        "mod tables;\n",
        "#[rustfmt::skip]\nmod other;\nmod tables;\n",
        "#[rustfmt::skip]\nfn f() {}\nmod tables;\n",
    ],
)
def test_a_module_the_parent_does_not_skip_is_formatted(project, fake, declaration):
    write(project / "src" / "main.rs", declaration)
    target = write(project / "src" / "tables.rs", MESSY)
    assert output(edit(project, target, fake)) == {}
    assert target.read_bytes() == CLEAN


def test_real_fragment_for_include_comes_with_a_hint(project, real):
    # valid for include!("data.rs"), but not a module: only Claude can tell
    source = b"[1, 2, 3]\n"
    target = write(project / "src" / "data.rs", source)
    assert "include!" in output(edit(project, target, real))["reason"]
    assert untouched(target, source)
    broken = write(project / "src" / "main.rs", BROKEN)
    assert "include!" not in output(edit(project, broken, real))["reason"]


# --- the plugin and its skill


def test_plugin_manifest_and_hook_registration():
    manifest = json.loads((RUST / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["version"] == "0.1.0"
    assert manifest["dependencies"] == ["core"]
    assert "userConfig" not in manifest
    (group,) = json.loads((RUST / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]["PostToolUse"]
    assert set(group["matcher"].split("|")) == {"Edit", "Write", "MultiEdit"}
    assert [hook["command"].split()[-1] for hook in group["hooks"]] == ["rustfmt_after_edit.py"]


def skill() -> tuple[dict[str, str], str]:
    _, front, body = (RUST / "skills" / "test" / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)
    return dict(line.split(": ", 1) for line in front.splitlines()), body


def test_skill_commands_go_through_the_permission_prompt():
    front, _ = skill()
    assert front["allowed-tools"] == "Read, Grep, Glob"


@pytest.mark.parametrize(
    ("shell", "setting"),
    [("bash", "RUSTUP_AUTO_INSTALL=0 "), ("powershell", "$env:RUSTUP_AUTO_INSTALL='0'; ")],
)
def test_skill_runs_narrow_then_workspace_then_clippy_offline(shell, setting):
    _, body = skill()
    (block,) = re.findall(rf"```{shell}\n(.*?)```", body, re.S)
    commands = [line for line in block.splitlines() if line.strip() and not line.startswith("#")]
    assert len(commands) == 3
    narrow, everything, clippy = commands
    assert "cargo test -p " in narrow and "--workspace" not in narrow
    assert "cargo test --workspace" in everything
    assert "cargo clippy --workspace" in clippy
    for command in commands:  # each one may run in a new shell, so none relies on the one before
        assert command.startswith(setting + "cargo "), command
        assert "--locked --offline" in command.split(" -- ")[0], command


def test_skill_uses_the_clippy_flags_of_the_ci():
    _, body = skill()
    assert ".github/workflows" in body and "clippy" in body


def test_skill_asks_before_any_download():
    _, body = skill()
    assert re.search(r"\bask\b", body, re.I)
    for command in ("cargo fetch", "cargo update", "rustup toolchain install", "rustup component add"):
        assert command in body  # named as things that need a yes first
