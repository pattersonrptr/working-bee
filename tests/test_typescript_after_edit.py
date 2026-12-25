"""typescript format_after_edit: the project's own ESLint, Prettier or Biome on the edited file.

The tools here are small fakes written at test time: a ``node_modules/<package>`` whose ``bin`` is a JS file that
logs how it was called and answers like the real tool. They need ``node`` (CI images have it).

The last tests use the real tools. They run when ``WORKING_BEE_NODE_MODULES`` names a ``node_modules`` folder
with eslint, prettier and @biomejs/biome in it, and skip otherwise.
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

PLUGIN = PLUGINS / "typescript"
HOOK = PLUGIN / "hooks" / "format_after_edit.py"
NODE = shutil.which("node")
REAL = os.environ.get("WORKING_BEE_NODE_MODULES", "")
needs_node = pytest.mark.skipif(NODE is None, reason="node not installed")
needs_real = pytest.mark.skipif(
    NODE is None or not REAL,
    reason="WORKING_BEE_NODE_MODULES does not name a node_modules with the real tools",
)
posix_only = pytest.mark.skipif(os.name == "nt", reason="needs POSIX links or file names")

SUFFIXES = [".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts"]
ESLINT_CONFIGS = [f"eslint.config.{ext}" for ext in ("js", "mjs", "cjs", "ts", "mts", "cts")] + [
    ".eslintrc",
    ".eslintrc.js",
    ".eslintrc.cjs",
    ".eslintrc.json",
    ".eslintrc.yaml",
    ".eslintrc.yml",
]
PRETTIER_CONFIGS = [
    ".prettierrc",
    *(
        f".prettierrc.{e}"
        for e in ("json", "yml", "yaml", "json5", "toml", "js", "mjs", "cjs", "ts", "mts", "cts")
    ),
    *(f"prettier.config.{e}" for e in ("js", "mjs", "cjs", "ts", "mts", "cts")),
]
BIOME_CONFIGS = ["biome.json", "biome.jsonc", ".biome.json", ".biome.jsonc"]

# package -> (bin name, entry file, "bin" given as a plain string)
PACKAGES = {
    "eslint": ("eslint", "bin/eslint.js", False),
    "prettier": ("prettier", "bin/prettier.cjs", True),
    "@biomejs/biome": ("biome", "bin/biome", False),
}

# Logs the call, marks the file when it was asked to write, then answers what reply.json says.
FAKE = """
const fs = require("fs"), path = require("path");
const args = process.argv.slice(2);
const entry = { tool: TOOL, home: path.resolve(__dirname, ".."), args, cwd: process.cwd(), node: process.execPath };
fs.appendFileSync(process.env.FAKE_LOG, JSON.stringify(entry) + "\\n");
const reply = JSON.parse(fs.readFileSync(path.join(__dirname, "reply.json"), "utf8"));
if (reply.sleep) Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, reply.sleep * 1000);
if (!reply.ignored && (args.includes("--fix") || args.includes("--write"))) {
  fs.appendFileSync(args[args.length - 1], "// " + TOOL + "\\n");
}
process.stdout.write(reply.stdout || "");
process.stderr.write(reply.stderr || "");
process.exitCode = reply.code || 0;
"""


def install(folder: Path, package: str, code: int = 0, stdout: str = "", stderr: str = "", **reply) -> Path:
    """A fake `package` in `folder`/node_modules; its default answer is the real tool's "all good"."""
    name, entry, plain = PACKAGES[package]
    home = folder / "node_modules" / package
    script = home / entry
    script.parent.mkdir(parents=True, exist_ok=True)
    manifest = {"name": package, "version": "0.0.0", "bin": entry if plain else {name: entry}}
    (home / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
    script.write_text(FAKE.replace("TOOL", json.dumps(name)), encoding="utf-8")
    if package == "eslint" and not stdout and not code:
        stdout = eslint_json([])
    answer = {"code": code, "stdout": stdout, "stderr": stderr, **reply}
    (script.parent / "reply.json").write_text(json.dumps(answer), encoding="utf-8")
    return home


def eslint_json(messages: list[dict]) -> str:
    return json.dumps([{"filePath": "/somewhere/a.ts", "messages": messages, "errorCount": len(messages)}])


def message(line: int, rule: str | None, text: str = "Something is wrong.", severity: int = 2) -> dict:
    return {"ruleId": rule, "severity": severity, "message": text, "line": line, "column": 5}


def biome_line(line: int, rule: str, text: str = "Something is wrong.", level: str = "error") -> str:
    where = f"file=/somewhere/a.ts,line={line},endLine={line},col=5,endColumn=9"
    return f"::{level} title={rule},{where}::{text}\n"


def put(path: Path, text: str = "") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def project(tmp_path: Path) -> Path:
    path = tmp_path / "project"
    path.mkdir()
    put(path / "package.json", '{"name": "demo", "private": true}')
    return path.resolve()


@pytest.fixture
def edit(project: Path, tmp_path: Path):
    """Runs the hook on a file, as an edit; `edit.calls()` is what the fakes logged."""
    log = tmp_path / "calls.log"

    def run(path: Path | str, tool: str = "Edit", session: str = "test", env: dict | None = None) -> dict:
        event = {
            "session_id": session,
            "hook_event_name": "PostToolUse",
            "tool_name": tool,
            "tool_input": {"file_path": str(path)},
            "tool_response": {},
        }
        extra = {"FAKE_LOG": str(log), "CLAUDE_PLUGIN_DATA": str(tmp_path / "data"), **(env or {})}
        result = run_hook("format_after_edit.py", event, project, plugin="typescript", env=extra)
        assert result.code == 0, result.stderr
        return json.loads(result.stdout) if result.stdout.strip() else {}

    def calls() -> list[dict]:
        return (
            [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]
            if log.exists()
            else []
        )

    run.calls = calls
    run.tools = lambda: [call["tool"] for call in calls()]
    run.log = log
    return run


def settings(project: Path, values: dict) -> None:
    put(project / ".claude" / "working-bee.json", json.dumps({"typescript": values}))


def note(out: dict) -> str:
    """The text of a note: context for Claude, not a problem to fix."""
    assert "decision" not in out, out
    return out["hookSpecificOutput"]["additionalContext"]


def same(left: str, right: Path) -> bool:
    return Path(left).resolve() == right.resolve()


# ESLint


@needs_node
@pytest.mark.parametrize("suffix", SUFFIXES)
def test_eslint_fixes_the_edited_file_only(project, edit, suffix):
    install(project, "eslint")
    put(project / "eslint.config.js")
    other = put(project / "src" / f"other{suffix}", "x\n")
    target = put(project / "src" / f"a{suffix}", "x\n")
    assert edit(target) == {}
    (call,) = edit.calls()
    assert call["tool"] == "eslint" and "--fix" in call["args"]
    assert call["args"][call["args"].index("--format") + 1] == "json"
    assert call["args"][-1] == f"./src/a{suffix}"
    assert same(call["cwd"], project)
    assert target.read_text() == "x\n// eslint\n"
    assert other.read_text() == "x\n"


@needs_node
@pytest.mark.parametrize("tool", ["Edit", "Write", "MultiEdit"])
def test_relative_paths_and_every_edit_tool(project, edit, tool):
    install(project, "eslint")
    put(project / "eslint.config.js")
    put(project / "a.ts", "x\n")
    edit("a.ts", tool)
    assert edit.tools() == ["eslint"]


@needs_node
@pytest.mark.parametrize("config", ESLINT_CONFIGS)
def test_every_eslint_config_name_counts(project, edit, config):
    install(project, "eslint")
    put(project / config)
    edit(put(project / "a.ts"))
    assert edit.tools() == ["eslint"]


@needs_node
def test_errors_go_back_with_file_line_and_rule_and_warnings_do_not(project, edit):
    messages = [message(7, "no-undef", "'foo' is not defined."), message(9, "no-console", severity=1)]
    install(project, "eslint", code=1, stdout=eslint_json(messages))
    put(project / "eslint.config.js")
    out = edit(put(project / "src" / "a.ts"))
    assert out["decision"] == "block"
    assert "src/a.ts:7" in out["reason"]
    assert "no-undef" in out["reason"] and "'foo' is not defined." in out["reason"]
    assert "no-console" not in out["reason"]


@needs_node
def test_warnings_alone_are_silent(project, edit):
    install(project, "eslint", stdout=eslint_json([message(9, "no-console", severity=1)]))
    put(project / "eslint.config.js")
    assert edit(put(project / "a.ts")) == {}
    assert edit.tools() == ["eslint"]


@needs_node
def test_a_syntax_error_has_no_rule_and_still_goes_back(project, edit):
    fatal = {**message(3, None, "Parsing error: Unexpected token"), "fatal": True}
    install(project, "eslint", code=1, stdout=eslint_json([fatal]))
    put(project / "eslint.config.js")
    out = edit(put(project / "a.ts"))
    assert out["decision"] == "block"
    assert "a.ts:3" in out["reason"] and "Parsing error" in out["reason"]
    assert "None" not in out["reason"]


@needs_node
def test_a_config_that_prints_does_not_hide_the_errors(project, edit):
    report = "loading config...\n[debug] ready\n" + eslint_json([message(7, "no-undef")]) + "\n"
    install(project, "eslint", code=1, stdout=report)
    put(project / "eslint.config.js")
    assert "no-undef" in edit(put(project / "a.ts"))["reason"]


# ESLint and Prettier


@needs_node
def test_eslint_runs_first_and_prettier_second(project, edit):
    install(project, "eslint")
    install(project, "prettier")
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    target = put(project / "a.ts", "x\n")
    assert edit(target) == {}
    assert edit.tools() == ["eslint", "prettier"]
    assert target.read_text() == "x\n// eslint\n// prettier\n"
    args = edit.calls()[1]["args"]
    assert "--write" in args and "--ignore-unknown" in args and args[-1] == "./a.ts"


@needs_node
@pytest.mark.parametrize("config", PRETTIER_CONFIGS)
def test_every_prettier_config_name_counts(project, edit, config):
    install(project, "prettier")
    put(project / config)
    edit(put(project / "a.ts"))
    assert edit.tools() == ["prettier"]


@needs_node
def test_keys_in_package_json_count(project, edit):
    install(project, "eslint")
    install(project, "prettier")
    put(project / "package.json", '{"eslintConfig": {}, "prettier": "@acme/prettier-config"}')
    edit(put(project / "a.ts"))
    assert edit.tools() == ["eslint", "prettier"]


@needs_node
def test_ignore_files_up_to_the_root_reach_prettier(project, edit):
    install(project, "prettier")
    package = project / "packages" / "web"
    put(package / ".prettierrc")
    ignores = [
        put(project / ".prettierignore"),
        put(project / ".gitignore"),
        put(package / ".prettierignore"),
    ]
    put(project / "packages" / "api" / ".prettierignore")  # another package's: not passed
    edit(put(package / "src" / "a.ts"))
    (call,) = edit.calls()
    passed = [call["args"][i + 1] for i, arg in enumerate(call["args"]) if arg == "--ignore-path"]
    assert {(package / path).resolve() for path in passed} == set(ignores)
    # Prettier 2 keeps only the last one, and by default it reads no .gitignore
    assert Path(passed[-1]).name == ".prettierignore"


# Biome


@needs_node
@pytest.mark.parametrize("config", BIOME_CONFIGS)
def test_biome_runs_and_prettier_does_not(project, edit, config):
    install(project, "@biomejs/biome")
    install(project, "prettier")
    put(project / config)
    put(project / ".prettierrc")
    assert edit(put(project / "a.ts")) == {}
    (call,) = edit.calls()
    assert call["tool"] == "biome"
    assert call["args"][:2] == ["check", "--write"] and "--no-errors-on-unmatched" in call["args"]
    assert "--diagnostic-level=error" in call["args"]  # Biome shows 20: warnings must not crowd errors out
    assert call["args"][-1] == "./a.ts"


@needs_node
def test_biome_errors_go_back_with_file_line_and_rule(project, edit):
    stdout = biome_line(4, "lint/suspicious/noDebugger", "Unexpected debugger.")
    stdout += biome_line(6, "lint/style/useConst", level="warning")
    install(
        project,
        "@biomejs/biome",
        code=1,
        stdout=stdout,
        stderr="check ----\n\n  x Some errors were emitted\n",
    )
    put(project / "biome.json")
    out = edit(put(project / "src" / "a.ts"))
    assert out["decision"] == "block"
    assert "src/a.ts:4" in out["reason"] and "lint/suspicious/noDebugger" in out["reason"]
    assert "Unexpected debugger." in out["reason"]
    assert "useConst" not in out["reason"] and "Some errors were emitted" not in out["reason"]


@needs_node
def test_a_file_biome_ignores_is_silent(project, edit):
    # exit 0 and a notice about the config on stderr: what Biome 2 does with --no-errors-on-unmatched
    install(project, "@biomejs/biome", ignored=True, stderr="biome.json:1:46 deserialize  DEPRECATED\n")
    put(project / "biome.json")
    target = put(project / "gen" / "a.ts", "x\n")
    assert edit(target) == {}
    assert edit.tools() == ["biome"]
    assert target.read_text() == "x\n"


# Monorepos


@needs_node
def test_hoisted_binary_runs_from_the_folder_with_the_config(project, edit):
    home = install(project, "eslint")
    package = project / "packages" / "web"
    put(package / "eslint.config.js")
    edit(put(package / "src" / "a.ts"))
    (call,) = edit.calls()
    assert same(call["home"], home)
    assert same(call["cwd"], package)
    assert call["args"][-1] == "./src/a.ts"


@needs_node
def test_the_closest_installed_version_wins(project, edit):
    install(project, "eslint")
    package = project / "packages" / "web"
    own = install(package, "eslint")
    put(package / "eslint.config.js")
    edit(put(package / "a.ts"))
    (call,) = edit.calls()
    assert same(call["home"], own)


@needs_node
def test_only_the_tools_of_the_files_package_run(project, edit):
    for package in PACKAGES:
        install(project, package)
    put(project / "packages" / "web" / "biome.json")
    put(project / "packages" / "api" / "eslint.config.js")
    put(project / "packages" / "api" / ".prettierrc")
    edit(put(project / "packages" / "web" / "a.ts"))
    assert edit.tools() == ["biome"]
    edit(put(project / "packages" / "api" / "a.ts"))
    assert edit.tools() == ["biome", "eslint", "prettier"]


@needs_node
def test_a_packages_biome_replaces_the_roots_eslint_and_prettier(project, edit):
    for package in PACKAGES:
        install(project, package)
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    put(project / "packages" / "web" / "biome.json")
    edit(put(project / "packages" / "web" / "a.ts"))
    assert edit.tools() == ["biome"]


@needs_node
def test_a_packages_prettier_replaces_the_roots_biome(project, edit):
    for package in PACKAGES:
        install(project, package)
    put(project / "biome.json")
    put(project / "packages" / "api" / "eslint.config.js")
    put(project / "packages" / "api" / ".prettierrc")
    edit(put(project / "packages" / "api" / "a.ts"))
    assert edit.tools() == ["eslint", "prettier"]


@needs_node
def test_configs_in_different_folders_both_count(project, edit):
    install(project, "eslint")
    install(project, "prettier")
    put(project / "eslint.config.js")
    put(project / "packages" / "web" / ".prettierrc")
    edit(put(project / "packages" / "web" / "a.ts"))
    eslint, prettier = edit.calls()
    assert same(eslint["cwd"], project) and eslint["args"][-1] == "./packages/web/a.ts"
    assert same(prettier["cwd"], project / "packages" / "web") and prettier["args"][-1] == "./a.ts"


@needs_node
def test_eslint_and_biome_in_the_same_folder_both_run(project, edit):
    install(project, "eslint", code=1, stdout=eslint_json([message(7, "no-undef")]))
    install(project, "@biomejs/biome", code=1, stdout=biome_line(4, "lint/suspicious/noDebugger"))
    put(project / "eslint.config.js")
    put(project / "biome.json")
    reason = edit(put(project / "a.ts"))["reason"]
    assert edit.tools() == ["eslint", "biome"]
    assert "no-undef" in reason and "noDebugger" in reason


# Paths


@needs_node
@pytest.mark.parametrize("name", ["app/[slug]/page.tsx", "R&D (x)/a b.ts", "-rf.ts", "src/--fix.ts"])
@pytest.mark.parametrize(
    ("package", "config"),
    [("eslint", "eslint.config.js"), ("prettier", ".prettierrc"), ("@biomejs/biome", "biome.json")],
)
def test_the_path_is_one_literal_argument(project, edit, package, config, name):
    install(project, package)
    put(project / config)
    target = put(project / name, "x\n")
    edit(target)
    (call,) = edit.calls()
    assert call["args"][-1] == f"./{name}"
    assert target.read_text().startswith("x\n//")  # the fake wrote to that very file


@needs_node
def test_the_js_entry_point_runs_with_node_never_a_cmd_file(project, edit):
    root = project / "R&D echo pwned"
    install(root, "eslint")
    put(root / "eslint.config.js")
    for name in ("eslint", "eslint.cmd", "eslint.bat"):
        put(root / "node_modules" / ".bin" / name, "this is not a program\n").chmod(0o755)
    assert edit(put(root / "a.ts")) == {}
    (call,) = edit.calls()
    assert Path(call["node"]).stem == "node"
    assert same(call["cwd"], root)


@needs_node
def test_a_planted_node_never_runs(project, edit, monkeypatch):
    install(project, "eslint")
    put(project / "eslint.config.js")
    target = put(project / "src" / "a.ts")
    for folder in (project, project / "src", project / "bin"):
        for name in ("node", "node.exe", "node.cmd"):
            put(folder / name, '#!/bin/sh\necho planted >> "$FAKE_LOG"\n').chmod(0o755)
    monkeypatch.chdir(project / "src")
    path = os.pathsep.join([".", "", str(project / "bin"), os.environ["PATH"]])
    assert edit(target, env={"PATH": path}) == {}
    (call,) = edit.calls()
    assert not Path(call["node"]).resolve().is_relative_to(project)


@needs_node
@posix_only
def test_a_link_on_path_to_a_node_inside_the_project_never_runs(project, edit, tmp_path):
    install(project, "eslint")
    put(project / "eslint.config.js")
    planted = put(project / "tools" / "node", '#!/bin/sh\necho planted >> "$FAKE_LOG"\n')
    planted.chmod(0o755)
    (tmp_path / "links").mkdir()
    (tmp_path / "links" / "node").symlink_to(planted)
    path = os.pathsep.join([str(tmp_path / "links"), os.environ["PATH"]])
    assert edit(put(project / "a.ts"), env={"PATH": path}) == {}
    assert edit.tools() == ["eslint"]


# Silence


@needs_node
def test_no_config_means_silence_even_with_the_tools_installed(project, edit, tmp_path):
    for package in PACKAGES:
        install(project, package)
        for folder in (project / "node_modules" / ".bin", tmp_path / "global"):
            put(folder / PACKAGES[package][0], '#!/bin/sh\necho planted >> "$FAKE_LOG"\n').chmod(0o755)
    put(project / ".editorconfig", "root = true\n")
    put(project / "package.json", '{"devDependencies": {"eslint": "*", "prettier": "*"}}')
    target = put(project / "a.ts", "x\n")
    path = os.pathsep.join([str(tmp_path / "global"), os.environ["PATH"]])
    assert edit(target, env={"PATH": path}) == {}
    assert not edit.log.exists()
    assert target.read_text() == "x\n"
    put(project / ".prettierrc")  # the same file, once the project opts in
    edit(target)
    assert edit.tools() == ["prettier"]


@needs_node
@pytest.mark.parametrize("text", ["{ half written", "[]", '{"prettier": null}'])
def test_an_odd_package_json_is_not_a_config(project, edit, text):
    install(project, "eslint")
    put(project / "package.json", text)
    assert edit(put(project / "a.ts")) == {}
    put(project / "eslint.config.js")
    edit(project / "a.ts")
    assert edit.tools() == ["eslint"]


@needs_node
def test_a_config_above_the_project_does_not_count(project, edit):
    install(project, "eslint")
    put(project.parent / "eslint.config.js")
    assert edit(put(project / "a.ts")) == {}
    assert edit.calls() == []


@needs_node
def test_files_inside_node_modules_are_left_alone(project, edit):
    install(project, "eslint")
    put(project / "eslint.config.js")
    assert edit(put(project / "node_modules" / "left-pad" / "index.js", "x\n")) == {}
    assert edit(put(project / "packages" / "web" / "node_modules" / "b" / "index.js", "x\n")) == {}
    assert edit.calls() == []
    edit(put(project / "index.js"))
    assert edit.tools() == ["eslint"]


@needs_node
@pytest.mark.parametrize("name", ["README.md", "data.json", "style.css", "app.py", "ts"])
def test_other_files_are_left_alone(project, edit, name):
    install(project, "prettier")
    put(project / ".prettierrc")
    assert edit(put(project / name, "x\n")) == {}
    assert edit.calls() == []


@needs_node
def test_files_outside_the_project_are_left_alone(project, edit, tmp_path):
    install(project, "eslint")
    put(project / "eslint.config.js")
    outside = put(tmp_path / "elsewhere" / "a.ts", "x\n")
    assert edit(outside) == {}
    assert edit("../elsewhere/a.ts") == {}
    assert edit(project / "missing.ts") == {}
    assert edit.calls() == []


@needs_node
@posix_only
def test_a_link_that_leaves_the_project_is_left_alone(project, edit, tmp_path):
    install(project, "eslint")
    put(project / "eslint.config.js")
    outside = put(tmp_path / "elsewhere" / "a.ts", "x\n")
    (project / "a.ts").symlink_to(outside)
    assert edit(project / "a.ts") == {}
    assert edit.calls() == []
    assert outside.read_text() == "x\n"


@pytest.mark.parametrize("event", [{}, {"tool_input": {}}, {"tool_input": {"file_path": None}}])
def test_unexpected_input_passes_quietly(project, event):
    put(project / "eslint.config.js")
    result = run_hook("format_after_edit.py", event, project, plugin="typescript")
    assert result.code == 0 and result.stdout == ""


def test_unexpected_errors_fail_open_and_debug_raises(project):
    def run(env: dict) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-I", str(HOOK)],
            input="not json",
            capture_output=True,
            text=True,
            env=env,
            timeout=30,
        )

    env = clean_env(project)
    assert run(env).returncode != 0
    del env["WORKING_BEE_DEBUG"]
    quiet = run(env)
    assert (quiet.returncode, quiet.stdout, quiet.stderr) == (0, "", "")


# A tool that is missing or fails


def test_missing_tools_are_one_note_per_session(project, edit):
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    put(project / "a.ts")
    put(project / "b.ts")
    text = note(edit(project / "a.ts"))
    assert "ESLint" in text and "Prettier" in text
    assert edit(project / "b.ts") == {}
    assert "ESLint" in note(edit(project / "b.ts", session="another"))


@needs_node
def test_a_missing_tool_does_not_stop_the_others(project, edit):
    install(project, "prettier")
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    assert "ESLint" in note(edit(put(project / "a.ts")))
    assert edit.tools() == ["prettier"]


@needs_node
def test_missing_node_is_one_note_per_session(project, edit, tmp_path):
    install(project, "eslint")
    put(project / "eslint.config.js")
    put(project / "a.ts")
    empty = {"PATH": str(tmp_path / "nothing")}
    assert "node" in note(edit(project / "a.ts", env=empty))
    assert edit(project / "a.ts", env=empty) == {}
    assert edit.calls() == []


@needs_node
@pytest.mark.parametrize(
    ("package", "config", "code", "stderr"),
    [
        ("eslint", "eslint.config.js", 2, "Invalid option '--format'"),
        (
            "eslint",
            "eslint.config.js",
            1,
            "TypeError: boom",
        ),  # exit 1 with no report is a crash, not a problem
        ("prettier", ".prettierrc", 2, "[error] Invalid configuration"),
        ("@biomejs/biome", "biome.json", 1, "Error: no such flag: `--write`"),
    ],
)
def test_a_tool_that_fails_gives_a_note(project, edit, package, config, code, stderr):
    install(project, package, code=code, stderr=f"\n{stderr}\n    at somewhere\n")
    put(project / config)
    text = note(edit(put(project / "a.ts")))
    assert stderr in text


@needs_node
def test_prettier_still_formats_after_eslint_fails(project, edit):
    install(project, "eslint", code=2, stderr="Oops! Something went wrong!")
    install(project, "prettier")
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    assert "Oops" in note(edit(put(project / "a.ts")))
    assert edit.tools() == ["eslint", "prettier"]


@needs_node
def test_a_tool_that_hangs_gives_a_note(project, tmp_path):
    install(project, "eslint", sleep=20)
    put(project / "eslint.config.js")
    put(project / "a.ts")
    code = (
        "import importlib.util, sys\n"
        "spec = importlib.util.spec_from_file_location('hook', sys.argv[1])\n"
        "hook = importlib.util.module_from_spec(spec)\n"
        "spec.loader.exec_module(hook)\n"
        "hook.TIMEOUT = 1\n"
        "sys.exit(hook.main())\n"
    )
    event = {"session_id": "test", "cwd": str(project), "tool_input": {"file_path": str(project / "a.ts")}}
    result = subprocess.run(
        [sys.executable, "-I", "-c", code, str(HOOK)],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        env={**clean_env(project), "FAKE_LOG": str(tmp_path / "calls.log")},
        timeout=15,
    )
    assert result.returncode == 0, result.stderr
    text = note(json.loads(result.stdout))
    assert "ESLint" in text and "1 s" in text


# What a tool prints is untrusted


@needs_node
def test_tool_text_is_cleaned_cut_and_limited(project, edit):
    evil = "\x1b[31mred\x1b[0m\x07 one\ntwo\u202e " + "A" * 5000
    messages = [message(n, "no-undef", evil) for n in range(1, 31)]
    install(project, "eslint", code=1, stdout=eslint_json(messages))
    put(project / "eslint.config.js")
    reason = edit(put(project / "a.ts"))["reason"]
    lines = reason.split("\n")
    assert max(len(line) for line in lines) <= 200
    assert len([line for line in lines if "no-undef" in line]) == 20
    assert "30" in lines[0] and "10 more" in lines[-1]
    assert not re.search(r"[\x00-\x09\x0b-\x1f\x7f-\x9f\u202e]|\[31m", reason)
    assert "red one two" in reason
    assert "ESLint" in lines[0] and "output" in lines[0].lower()


@needs_node
def test_a_huge_error_line_is_cut_in_a_note_too(project, edit):
    install(project, "eslint", code=2, stderr="\x1b[31m" + "B" * 100_000)
    put(project / "eslint.config.js")
    text = note(edit(put(project / "a.ts")))
    assert "\x1b" not in text and "BBB" in text
    assert max(len(line) for line in text.split("\n")) <= 200


# Settings


@needs_node
def test_fix_off_still_reports(project, edit):
    install(project, "eslint", code=1, stdout=eslint_json([message(7, "no-undef")]))
    put(project / "eslint.config.js")
    settings(project, {"fix": False})
    target = put(project / "a.ts", "x\n")
    assert "no-undef" in edit(target)["reason"]
    assert "--fix" not in edit.calls()[0]["args"]
    assert target.read_text() == "x\n"


@needs_node
def test_format_off_skips_prettier(project, edit):
    install(project, "eslint")
    install(project, "prettier")
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    settings(project, {"format": False})
    edit(put(project / "a.ts"))
    assert edit.tools() == ["eslint"]


@needs_node
@pytest.mark.parametrize(
    ("values", "expected"),
    [
        ({"format": False}, [("lint", True)]),
        # formatted first, so the lines in the report are the ones left in the file
        ({"fix": False}, [("format", True), ("lint", False)]),
        ({"fix": False, "format": False}, [("lint", False)]),
        ({"fix": False, "report": False}, [("format", True)]),
        ({"report": False}, [("check", True)]),
    ],
)
def test_biome_follows_fix_and_format(project, edit, values, expected):
    install(project, "@biomejs/biome")
    put(project / "biome.json")
    settings(project, values)
    edit(put(project / "a.ts"))
    assert [(call["args"][0], "--write" in call["args"]) for call in edit.calls()] == expected


@needs_node
def test_report_off_hands_nothing_back(project, edit):
    install(project, "eslint", code=1, stdout=eslint_json([message(7, "no-undef")]))
    put(project / "eslint.config.js")
    put(project / ".prettierrc")  # declared, not installed
    settings(project, {"report": False})
    target = put(project / "a.ts", "x\n")
    assert edit(target) == {}
    assert target.read_text() == "x\n// eslint\n"


@needs_node
def test_everything_off_runs_nothing(project, edit):
    install(project, "eslint")
    put(project / "eslint.config.js")
    settings(project, {"fix": False, "format": False, "report": False})
    assert edit(put(project / "a.ts")) == {}
    assert edit.calls() == []


# The plugin and its skill


def test_the_plugin_is_in_the_catalog():
    marketplace = json.loads(
        (PLUGINS.parent / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8")
    )
    assert "typescript" in {entry["name"] for entry in marketplace["plugins"]}
    data = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    assert data["version"] == "0.1.0" and data["dependencies"] == ["core"]
    assert "userConfig" not in data
    core = PLUGINS / "core" / "hooks" / "run.sh"
    assert (PLUGIN / "hooks" / "run.sh").read_bytes() == core.read_bytes()


def test_the_skill_cannot_run_commands_without_asking():
    front = (PLUGIN / "skills" / "test" / "SKILL.md").read_text(encoding="utf-8").split("---\n", 2)[1]
    assert re.search(r"^allowed-tools: Read, Grep, Glob$", front, re.M)


def test_the_skill_names_what_it_must_follow():
    folder = PLUGIN / "skills" / "test"
    text = "\n".join(path.read_text(encoding="utf-8") for path in sorted(folder.rglob("*.md")))
    skill = (folder / "SKILL.md").read_text(encoding="utf-8")
    assert skill.index("`packageManager`") < skill.index("`pnpm-lock.yaml`")
    for lock in ("package-lock.json", "yarn.lock", "bun.lock"):
        assert lock in skill
    for needed in ("bun run test", "tsc --noEmit", "watch"):
        assert needed in text
    assert "COREPACK_ENABLE_NETWORK=0" in text  # Bash
    assert re.search(r"\$env:COREPACK_ENABLE_NETWORK ?= ?['\"]0['\"]", text)  # PowerShell


# Added after the review and QA of the first version


@needs_node
def test_a_prettier_failure_is_not_hidden_by_other_problems(project, edit):
    install(project, "eslint", code=1, stdout=eslint_json([message(7, "no-undef")]))
    install(project, "prettier", code=2, stderr="[error] Invalid configuration")
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    out = edit(put(project / "a.ts"))
    assert "no-undef" in out["reason"]
    assert "Invalid configuration" in out["hookSpecificOutput"]["additionalContext"]


@needs_node
def test_a_syntax_error_is_not_reported_twice(project, edit):
    install(project, "eslint", code=1, stdout=eslint_json([message(3, None, "Parsing error: Unexpected")]))
    install(project, "prettier", code=2, stderr="[error] a.ts: SyntaxError: Expression expected. (3:5)")
    put(project / "eslint.config.js")
    put(project / ".prettierrc")
    out = edit(put(project / "a.ts"))
    assert "Parsing error" in out["reason"] and "hookSpecificOutput" not in out


@needs_node
def test_the_packages_own_ignore_file_comes_last(project, edit):
    # Prettier 2 keeps only the last --ignore-path: the one it would read when run by hand in that folder
    install(project, "prettier")
    package = project / "packages" / "web"
    put(package / ".prettierrc")
    put(project / ".prettierignore")
    own = put(package / ".prettierignore")
    edit(put(package / "a.ts"))
    args = edit.calls()[0]["args"]
    last = [args[i + 1] for i, arg in enumerate(args) if arg == "--ignore-path"][-1]
    assert (package / last).resolve() == own


@needs_node
@pytest.mark.parametrize("name", ["a.ts", "a.tsx", "a.mts", "a.cts"])
def test_eslintrc_without_a_typescript_parser_does_not_block_valid_code(project, edit, name):
    # ESLint 8 skips .ts files on its own, but parses one named on the command line, as JavaScript
    fatal = message(1, None, "Parsing error: The keyword 'interface' is reserved")
    install(project, "eslint", code=1, stdout=eslint_json([fatal]))
    put(project / ".eslintrc.json")
    text = note(edit(put(project / name)))
    assert "Parsing error" in text and "ESLint" in text


@needs_node
def test_eslintrc_syntax_errors_in_javascript_and_other_errors_still_go_back(project, edit):
    fatal = message(1, None, "Parsing error: Unexpected token")
    install(project, "eslint", code=1, stdout=eslint_json([fatal, message(7, "no-undef")]))
    put(project / ".eslintrc.json")
    assert "Parsing error" in edit(put(project / "a.js"))["reason"]
    assert "no-undef" in edit(put(project / "a.ts"))["reason"]


@needs_node
@pytest.mark.parametrize(
    ("parser", "blocks"), [("/x/node_modules/@typescript-eslint/parser/index.js", True), (None, False)]
)
def test_eslintrc_syntax_errors_go_back_when_there_is_a_typescript_parser(project, edit, parser, blocks):
    report = eslint_json([message(3, None, "Parsing error: ',' expected.")])
    config = json.dumps({"parser": parser, "rules": {}}, indent=2)  # what eslint --print-config prints
    script = install(project, "eslint") / "bin" / "eslint.js"
    script.write_text(
        f"const config = process.argv.includes('--print-config');\n"
        f"process.stdout.write(config ? {json.dumps(config)} : {json.dumps(report)});\n"
        "process.exitCode = config ? 0 : 1;\n",
        encoding="utf-8",
    )
    put(project / ".eslintrc.json")
    out = edit(put(project / "src" / "a.ts"))
    if blocks:
        assert out["decision"] == "block" and "src/a.ts:3" in out["reason"]
        assert "hookSpecificOutput" not in out
    else:
        assert "src/a.ts:3" in note(out) and "parser" in note(out)


def test_claude_code_waits_for_the_parser_question_too():
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    limit = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["timeout"]
    per_run = int(re.search(r"^TIMEOUT = (\d+)$", HOOK.read_text(encoding="utf-8"), re.M).group(1))
    assert limit > 4 * per_run


def test_the_skill_runs_the_closest_tests_before_the_whole_suite():
    skill = (PLUGIN / "skills" / "test" / "SKILL.md").read_text(encoding="utf-8")
    steps = skill.split("## 2.", 1)[1].split("## 3.", 1)[0]
    assert steps.index("tests closest to the change") < steps.index("whole suite")


def test_claude_code_waits_longer_than_the_slowest_edit():
    hooks = json.loads((PLUGIN / "hooks" / "hooks.json").read_text(encoding="utf-8"))
    limit = hooks["hooks"]["PostToolUse"][0]["hooks"][0]["timeout"]
    per_run = int(re.search(r"^TIMEOUT = (\d+)$", HOOK.read_text(encoding="utf-8"), re.M).group(1))
    assert limit > 3 * per_run  # ESLint, then Biome's format and lint when fix is off


@needs_node
def test_relative_path_entries_are_skipped_outside_the_project_too(project, edit, tmp_path, monkeypatch):
    install(project, "eslint")
    put(project / "eslint.config.js")
    for name in ("node", "node.exe"):
        put(tmp_path / "elsewhere" / "bin" / name, '#!/bin/sh\necho planted >> "$FAKE_LOG"\n').chmod(0o755)
    monkeypatch.chdir(tmp_path / "elsewhere")
    path = os.pathsep.join(["bin", os.environ["PATH"]])
    assert edit(put(project / "a.ts"), env={"PATH": path}) == {}
    assert edit.tools() == ["eslint"]


@needs_node
def test_a_missing_tool_is_never_downloaded(project, edit, tmp_path):
    for name in ("npx", "npm", "pnpm", "yarn", "bun", "bunx", "corepack"):
        for file in (name, f"{name}.exe", f"{name}.cmd"):
            put(tmp_path / "global" / file, '#!/bin/sh\necho planted >> "$FAKE_LOG"\n').chmod(0o755)
    put(project / "eslint.config.js")
    path = os.pathsep.join([str(tmp_path / "global"), os.environ["PATH"]])
    assert "ESLint" in note(edit(put(project / "a.ts"), env={"PATH": path}))
    assert not edit.log.exists()


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def test_the_skill_forbids_downloads_and_watch_mode():
    skill = flat(PLUGIN / "skills" / "test" / "SKILL.md")
    assert "Never download anything without asking" in skill
    assert re.search(r"Never use [^.]*`npx`", skill)
    assert re.search(r"[Nn]ever [^.]*watch mode", skill)
    assert "--watchAll=false" in skill and "`--run`" in skill
    assert skill.index("whole suite") < skill.index("tsc --noEmit")
    assert "`typecheck`" in skill


def test_the_readme_says_what_runs_without_a_prompt_and_how_to_stop_it():
    readme = flat(PLUGIN / "README.md")
    assert "without a permission prompt" in readme
    for needed in (
        "ESLint",
        "Prettier",
        "Biome",
        '"fix": ',
        '"format": ',
        '"report": ',
        "/plugin disable typescript",
    ):
        assert needed in readme
    assert re.search(r"configurations? [^.]*(is|are) code", readme)
    assert re.search(r"Claude (itself )?(has )?(just )?(writes|wrote|written|changes)", readme)
    assert "Plug'n'Play" in readme


# The real tools


@pytest.fixture
def real(project: Path) -> Path:
    (project / "node_modules").symlink_to(Path(REAL).resolve(), target_is_directory=True)
    return project


@needs_real
def test_real_eslint_fixes_and_reports(real, edit):
    put(
        real / "eslint.config.mjs",
        'export default [{ rules: { "no-var": 2, "no-undef": 2, "no-debugger": 1 } }];\n',
    )
    target = put(real / "app" / "[slug]" / "-page.js", "var a = 1;\ndebugger;\nmissing(a);\n")
    out = edit(target)
    assert target.read_text().startswith("let a = 1;")
    assert "app/[slug]/-page.js:3" in out["reason"] and "no-undef" in out["reason"]
    assert "no-debugger" not in out["reason"]


@needs_real
def test_real_prettier_formats_and_respects_the_root_ignore_file(real, edit):
    package = real / "packages" / "web"
    put(package / ".prettierrc", "{}")
    put(real / ".prettierignore", "/packages/web/gen/\n")
    put(real / ".gitignore", "/packages/web/dist/\n")
    target = put(package / "app" / "[slug]" / "-page.tsx", "const   a=1\n")
    assert edit(target) == {}
    assert target.read_text() == "const a = 1;\n"
    for folder in ("gen", "dist"):
        ignored = put(package / folder / "a.ts", "const   a=1\n")
        assert edit(ignored) == {}
        assert ignored.read_text() == "const   a=1\n"


@needs_real
def test_real_biome_fixes_reports_and_ignores(real, edit):
    put(real / "biome.json", '{"files": {"includes": ["**", "!gen"]}}')
    target = put(real / "app" / "[slug]" / "-page.ts", "debugger\nexport const   a=1\n")
    out = edit(target)
    assert "export const a = 1;" in target.read_text()
    assert "app/[slug]/-page.ts:1" in out["reason"] and "noDebugger" in out["reason"]
    ignored = put(real / "gen" / "a.ts", "debugger\n")
    assert edit(ignored) == {}
    assert ignored.read_text() == "debugger\n"


@needs_real
@pytest.mark.parametrize("config", ["eslint.config.mjs", ".prettierrc", "biome.json"])
def test_a_real_tool_with_a_broken_config_gives_a_note(real, edit, config):
    put(real / config, "{ nope")
    assert note(edit(put(real / "a.ts", "const a = 1;\n")))


# --- the event's encoding


@needs_node
def test_the_event_is_read_as_utf8_on_windows_too(project, edit):
    """Python on Windows opens stdin as cp1252, where an accent in a path would turn into other characters."""
    install(project, "eslint")
    put(project / "eslint.config.js")
    target = put(project / "a\u00e7\u00e3o.ts", "x\n")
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
        env={**clean_env(project), "FAKE_LOG": str(edit.log)},
        timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert edit.tools() == ["eslint"]
