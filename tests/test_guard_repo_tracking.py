"""guard_commands judges a commit or push by the repository and branch it really lands on."""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import git, run_hook

COMMIT = 'git commit -m "x"'


def bash(command: str, cwd: Path, tool: str = "Bash"):
    event = {"hook_event_name": "PreToolUse", "tool_name": tool, "tool_input": {"command": command}}
    return run_hook("guard_commands.py", event, cwd)


@pytest.fixture
def on_main(repo: Path) -> Path:
    return repo


@pytest.fixture
def on_feature(tmp_path: Path) -> Path:
    """A second repository, next to ``on_main``, checked out on a feature branch."""
    path = tmp_path / "other"
    path.mkdir()
    git(path, "init", "-q", "-b", "main")
    identity = ["-c", "user.email=test@example.com", "-c", "user.name=Test", "-c", "commit.gpgsign=false"]
    git(path, *identity, "commit", "-q", "--allow-empty", "-m", "init")
    git(path, "switch", "-q", "-c", "feat/x")
    return path


# --- cd moves to another repository ----------------------------------------


@pytest.mark.parametrize("join", ["\n", " && ", "; "])
def test_cd_to_a_feature_repo_passes(on_main, on_feature, join):
    assert bash(f'cd "{on_feature}"{join}{COMMIT}', on_main).allowed


@pytest.mark.parametrize("join", ["\n", " && ", "; "])
def test_cd_to_a_repo_on_main_is_denied(on_main, on_feature, join):
    assert bash(f'cd "{on_main}"{join}{COMMIT}', on_feature).denied
    assert bash(f'cd "{on_main}"{join}git push', on_feature).denied


def test_relative_cd_is_followed_step_by_step(on_main, on_feature):
    assert bash(f"cd .. && cd other && {COMMIT}", on_main).allowed
    assert bash(f"cd .. && cd project && {COMMIT}", on_feature).denied


def test_powershell_set_location_is_followed(on_main, on_feature):
    assert bash(f'Set-Location -Path "{on_feature}"; {COMMIT}', on_main, "PowerShell").allowed
    assert bash(f'Set-Location -Path "{on_main}"; {COMMIT}', on_feature, "PowerShell").denied


@pytest.mark.parametrize("target", ["$SOMEWHERE", "-", "missing-folder", "`pwd`"])
def test_cd_to_an_unknown_place_keeps_the_current_repo(on_main, on_feature, target):
    assert bash(f"cd {target} && {COMMIT}", on_main).denied
    assert bash(f"cd {target} && {COMMIT}", on_feature).allowed


def test_cd_inside_a_subshell_ends_with_it(on_main, on_feature):
    assert bash(f'(cd "{on_feature}" && {COMMIT})', on_main).allowed
    assert bash(f'(cd "{on_main}" && {COMMIT})', on_feature).denied
    assert bash(f'(cd "{on_feature}" && {COMMIT}) && {COMMIT}', on_main).denied
    assert bash(f'(cd "{on_main}" && git status) && {COMMIT}', on_feature).allowed


def test_dash_c_is_relative_to_the_cd(on_main, on_feature):
    assert bash("cd .. && git -C other commit -m x", on_main).allowed
    assert bash("cd .. && git -C project commit -m x", on_feature).denied


# --- each repository keeps its own branch ----------------------------------


def test_two_repos_in_one_command_are_judged_apart(on_main, on_feature):
    both = f'git -C "{on_feature}" commit -m x && git -C "{on_main}" commit -m x'
    assert bash(both, on_feature).denied
    assert bash(f'git -C "{on_feature}" push && {COMMIT}', on_main).denied
    assert bash(f'git -C "{on_feature}" commit -m x && git -C "{on_feature}" push', on_main).allowed


def test_switch_in_one_repo_does_not_free_the_other(on_main, on_feature):
    assert bash(f'git -C "{on_feature}" switch -c feat/y && {COMMIT}', on_main).denied
    assert bash(f'git -C "{on_main}" switch -c feat/y && git -C "{on_main}" commit -m x', on_feature).allowed


def test_subfolders_share_the_branch_of_their_repo(on_main):
    (on_main / "sub").mkdir()
    assert bash(f"git switch -c feat/y && cd sub && {COMMIT}", on_main).allowed


# --- the branch after switch or checkout -----------------------------------


@pytest.mark.parametrize("move", ["git switch main", "git checkout main", "git checkout -q main"])
def test_moving_to_main_is_denied(on_feature, move):
    assert bash(f"{move} && {COMMIT}", on_feature).denied
    assert bash(f"{move} && git push", on_feature).denied


@pytest.mark.parametrize(
    "move",
    [
        "git switch -c feat/y",
        "git switch -qc feat/y",
        "git switch --create=feat/y",
        "git switch -c feat/y main",
        "git switch -c feat/y origin/main --no-track",
        "git checkout -b feat/y",
        "git checkout -b feat/y main",
        "git switch feat/existing",
        "git checkout feat/existing",
        "git switch --detach main",
    ],
)
def test_moving_off_main_passes(on_main, move):
    git(on_main, "branch", "feat/existing")
    assert bash(f"{move} && {COMMIT}", on_main).allowed


@pytest.mark.parametrize("move", ["git switch -", "git checkout $BRANCH"])
def test_unknown_destination_passes(on_main, move):
    assert bash(f"{move} && {COMMIT}", on_main).allowed


@pytest.mark.parametrize(
    "restore", ["git checkout -- README.md", "git checkout README.md", "git checkout HEAD README.md"]
)
def test_restoring_a_file_does_not_change_the_branch(on_main, restore):
    assert bash(f"{restore} && {COMMIT}", on_main).denied


def test_the_last_move_wins(on_main):
    assert bash(f"git switch -c feat/y && git switch main && {COMMIT}", on_main).denied
    assert bash(f"git switch main && git switch -c feat/y && {COMMIT}", on_main).allowed


@pytest.mark.parametrize("redirect", ["2>/dev/null", "> /dev/null 2>&1", "&>/dev/null"])
def test_redirections_are_not_arguments(on_main, on_feature, redirect):
    assert bash(f'cd "{on_feature}" {redirect} && {COMMIT}', on_main).allowed
    assert bash(f'cd "{on_main}" {redirect} && {COMMIT}', on_feature).denied
    git(on_main, "branch", "feat/existing")
    assert bash(f"git checkout feat/existing {redirect} && {COMMIT}", on_main).allowed
    assert bash(f"git checkout main {redirect} && {COMMIT}", on_feature).denied
