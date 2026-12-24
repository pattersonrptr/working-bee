"""java plugin: a test skill that uses the project's build tool, offline first, and no hook.

These tests prove what the skill says, not what Claude does with it: that is in docs/manual-checks.md.
"""

from __future__ import annotations

import json
import re

import pytest
from conftest import ROOT

JAVA = ROOT / "plugins" / "java"
SKILL = JAVA / "skills" / "test" / "SKILL.md"


def skill() -> tuple[dict[str, str], str]:
    assert SKILL.is_file(), "the java plugin has no test skill"
    parts = SKILL.read_text(encoding="utf-8").split("---\n", 2)
    assert len(parts) == 3, "SKILL.md has no frontmatter"
    return dict(line.split(": ", 1) for line in parts[1].splitlines()), parts[2]


def commands(shell: str) -> list[str]:
    _, body = skill()
    blocks = re.findall(rf"```{shell}\n(.*?)```", body, re.S)
    assert blocks, f"no {shell} commands in the skill"
    lines = [line.strip() for block in blocks for line in block.splitlines()]
    return [line for line in lines if line and not line.startswith("#")]


def paragraph(*words: str) -> str:
    """The first paragraph or list item that has all the words."""
    _, body = skill()
    for text in re.split(r"\n\n|\n(?=- )", body):
        if all(word in text for word in words):
            return " ".join(text.split())
    raise AssertionError(f"no paragraph of the skill has {words}")


# --- the plugin


def test_plugin_has_the_skill_and_no_hooks():
    path = JAVA / ".claude-plugin" / "plugin.json"
    assert path.is_file(), "the java plugin has no manifest"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    assert manifest["name"] == "java"
    assert manifest["version"] == "0.1.0"
    assert manifest["dependencies"] == ["core"]
    assert "hooks" not in manifest and not (JAVA / "hooks").exists()
    assert [folder.name for folder in (JAVA / "skills").iterdir()] == ["test"]
    assert SKILL.is_file()


def test_marketplace_offers_the_plugin():
    market = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    assert "./plugins/java" in [entry["source"] for entry in market["plugins"]]


def test_skill_commands_go_through_the_permission_prompt():
    front, _ = skill()
    assert front["allowed-tools"] == "Read, Grep, Glob"


# --- which build tool


def test_table_goes_from_the_wrappers_to_the_installed_tools():
    _, body = skill()
    rows = [
        [cell.strip() for cell in line.strip("|").split("|")]
        for line in body.splitlines()
        if line.startswith("| `")
    ]
    assert [re.findall(r"`([^`]+)`", row[0])[0] for row in rows] == [
        "mvnw",
        "gradlew",
        "pom.xml",
        "build.gradle",
    ]
    mvnw, gradlew, pom, gradle = rows
    assert "`./mvnw`" in mvnw[1] and r"`.\mvnw.cmd`" in mvnw[1]
    assert "`./gradlew`" in gradlew[1] and r"`.\gradlew.bat`" in gradlew[1]
    assert pom[1] == "`mvn`"
    assert "`build.gradle.kts`" in gradle[0] and gradle[1] == "`gradle`"


# --- what it runs


@pytest.mark.parametrize(
    ("shell", "maven", "gradle"),
    [("bash", "./mvnw ", "./gradlew "), ("powershell", ".\\mvnw.cmd ", ".\\gradlew.bat ")],
)
def test_every_command_is_offline_and_goes_narrow_then_wide_then_spotless(shell, maven, gradle):
    lines = commands(shell)
    by_tool = {tool: [line for line in lines if line.startswith(tool)] for tool in (maven, gradle)}
    assert sum(map(len, by_tool.values())) == len(lines), "a command that is neither Maven nor Gradle"

    narrow, everything, spotless = by_tool[maven]
    assert all(" -o " in line for line in by_tool[maven])
    assert " test " in narrow and "-Dtest=" in narrow
    assert everything.endswith(" test")
    assert spotless.endswith(" spotless:check")

    narrow, everything, spotless = by_tool[gradle]
    assert all(" --offline " in line for line in by_tool[gradle])
    assert ":test " in narrow and "--tests " in narrow
    assert everything.endswith(" test")
    assert spotless.endswith(" spotlessCheck")


def test_powershell_quotes_the_properties():
    # Windows PowerShell splits an unquoted -Da.b=c at the dot
    (narrow, *_) = [line for line in commands("powershell") if "-D" in line]
    assert re.findall(r"(\S)-D", narrow) == ["'", "'"]


def test_narrow_maven_run_builds_the_modules_it_needs():
    # without -am a sibling module comes from ~/.m2 (old or missing); with it, the siblings have no such test
    for shell in ("bash", "powershell"):
        (narrow,) = [line for line in commands(shell) if "-Dtest=" in line]
        assert " -am " in narrow
        assert "-Dsurefire.failIfNoSpecifiedTests=false" in narrow


def test_a_maven_success_with_no_tests_is_not_a_pass():
    assert re.search(r"\bnot a pass\b", paragraph("BUILD SUCCESS", "Tests run:"))


# --- downloads


def test_a_missing_dependency_is_a_question():
    text = paragraph("-o", "--offline", "missing")
    assert re.search(r"\bask\b", text) and re.search(r"\b[Nn]ever\b", text)


def test_the_wrapper_is_checked_before_it_can_download_the_build_tool():
    _, body = skill()
    assert body.index("distributionUrl") < body.index("```"), "the check comes before the first command"
    for properties in (".mvn/wrapper/maven-wrapper.properties", "gradle/wrapper/gradle-wrapper.properties"):
        assert properties in body
    for cache in ("~/.m2/wrapper/dists", "~/.gradle/wrapper/dists"):
        assert cache in body
    assert re.search(r"\bask\b", paragraph("distributionUrl"))


# --- Spotless


def test_spotless_only_checks_and_only_when_declared():
    text = paragraph("Spotless", "declare")
    assert "spotless-maven-plugin" in text and "com.diffplug.spotless" in text
    _, body = skill()
    for apply in ("spotless:apply", "spotlessApply"):
        assert not any(apply in line for shell in ("bash", "powershell") for line in commands(shell))
        assert re.search(r"[Nn]ever", paragraph(apply))


# --- found in review


def test_the_nearest_build_file_decides_the_tool():
    # a Gradle wrapper at the root must not win over a Maven project next to the change
    text = paragraph("nearest", "`pom.xml`", "`build.gradle`")
    assert "repository root" in text and "wrapper" in text


def test_the_projects_own_command_follows_the_same_download_rules():
    text = paragraph("`AGENTS.md`", "`Makefile`")
    assert "offline" in text and "wrapper" in text and re.search(r"\bask\b", text)


def test_the_same_version_from_another_url_counts_as_missing():
    # both wrappers name the folder after a hash of the whole URL
    text = paragraph("distributionUrl")
    assert "hash" in text and "`mvnw.url`" in text and ".ok`" in text
    assert "maven-wrapper.jar" in text  # the older Maven wrapper downloads this one too
    assert re.search(r"\bdoubt\b", text)


def test_zero_tests_run_is_not_a_pass():
    # Surefire prints "Tests run: 0" and BUILD SUCCESS for a right class with a wrong method
    assert "`Tests run: 0`" in paragraph("BUILD SUCCESS", "Tests run:")


def test_spotless_declared_in_one_maven_module_runs_there():
    assert "-pl <module>" in paragraph("Spotless", "declare")
