"""memory's handoff_nudge: one line of context at session start and on wrap-up, never a block."""

from __future__ import annotations

import json

import pytest
from conftest import run_hook


def start(project, source="startup"):
    return run_hook(
        "handoff_nudge.py", {"hook_event_name": "SessionStart", "source": source}, project, plugin="memory"
    )


def prompt(project, text):
    return run_hook(
        "handoff_nudge.py", {"hook_event_name": "UserPromptSubmit", "prompt": text}, project, plugin="memory"
    )


def context(result) -> str:
    assert result.code == 0
    return json.loads(result.stdout)["hookSpecificOutput"]["additionalContext"] if result.stdout else ""


def write_handoff(project, path="docs/HANDOFF.md"):
    file = project / path
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text("# Handoff\n")


def set_path(project, value):
    (project / ".claude").mkdir(exist_ok=True)
    (project / ".claude" / "working-bee.json").write_text(json.dumps({"memory": {"handoff": value}}))


# SessionStart


def test_start_points_to_existing_handoff(repo):
    write_handoff(repo)
    result = start(repo)
    assert result.code == 0
    assert "docs/HANDOFF.md" in result.stdout and "/memory:session-handoff" in result.stdout


def test_start_without_handoff_is_silent(repo):
    assert (start(repo).code, start(repo).stdout) == (0, "")


def test_start_after_compaction_is_silent(repo):
    write_handoff(repo)
    assert start(repo, source="compact").stdout == ""


def test_start_uses_configured_path(repo):
    write_handoff(repo, ".claude/handoff.md")
    set_path(repo, ".claude/handoff.md")
    assert ".claude/handoff.md" in start(repo).stdout


@pytest.mark.parametrize("value", ["../outside.md", "/etc/handoff.md", "C:/handoff.md", 42, ""])
def test_start_ignores_unsafe_or_invalid_path(repo, value):
    write_handoff(repo)
    set_path(repo, value)
    assert "docs/HANDOFF.md" in start(repo).stdout


def test_start_with_broken_config_falls_back_to_default(repo):
    write_handoff(repo)
    (repo / ".claude").mkdir()
    (repo / ".claude" / "working-bee.json").write_text("{not json")
    assert "docs/HANDOFF.md" in start(repo).stdout


# UserPromptSubmit


@pytest.mark.parametrize(
    "text",
    [
        "vamos parar por hoje",
        "Vamos encerrar aqui, valeu!",
        "por hoje é só",
        "chega por hoje",
        "até amanhã",
        "salva o progresso",
        "let's wrap up",
        "wrap up",
        "wrapping up for today",
        "ok, let's stop here for today",
        "That's it for today, thanks",
        "let\u2019s call it a day",
        "save progress please",
    ],
)
def test_wrap_up_phrases_nudge(repo, text):
    out = context(prompt(repo, text))
    assert "/memory:session-handoff" in out and "docs/HANDOFF.md" in out


@pytest.mark.parametrize(
    "text",
    [
        "onde paramos?",
        "fix the parser bug",
        "o loop deveria parar quando a lista acaba",
        "vamos parar de usar requests",
        "wrap up the error in a custom exception and log it",
        "the function should stop here if x is None",
        "",
        "vamos parar por hoje " + "x" * 300,  # a long prompt is a request, not a goodbye
    ],
)
def test_other_prompts_are_silent(repo, text):
    assert context(prompt(repo, text)) == ""


def test_other_events_are_silent(repo):
    result = run_hook("handoff_nudge.py", {"hook_event_name": "Stop"}, repo, plugin="memory")
    assert (result.code, result.stdout) == (0, "")
