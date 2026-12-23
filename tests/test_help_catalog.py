"""/core:help reads a catalog generated from the plugins; it and the README must match the plugins on disk."""

from __future__ import annotations

import json
import re
import sys

import pytest
from conftest import ROOT

sys.path.insert(0, str(ROOT / "tools"))
import build_help_catalog  # noqa: E402

MARKETPLACE = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))


def test_help_catalog_is_up_to_date():
    for name, expected in build_help_catalog.build().items():
        path = build_help_catalog.OUT / name
        assert path.read_text(encoding="utf-8") == expected, (
            f"{path.relative_to(ROOT)} is stale: run python -I tools/build_help_catalog.py"
        )


def test_help_catalog_names_every_skill_and_hook():
    catalog = (build_help_catalog.OUT / "catalog.md").read_text(encoding="utf-8")
    for entry in MARKETPLACE["plugins"]:
        plugin = ROOT / entry["source"]
        for skill in plugin.glob("skills/*/SKILL.md"):
            assert f"`/{entry['name']}:{skill.parent.name}" in catalog
        for _, _, script in build_help_catalog.hooks(plugin):
            assert f"`{script.name}`" in catalog


@pytest.mark.parametrize("name", ["README.md", "README.pt-BR.md"])
def test_readme_plugin_table_matches_the_manifests(name):
    readme = (ROOT / name).read_text(encoding="utf-8")
    rows = dict(re.findall(r"^\| \[`([\w-]+)`\]\(plugins/[\w-]+/\) \|.*\| ✅ (\d+\.\d+\.\d+)", readme, re.M))
    expected = {}
    for entry in MARKETPLACE["plugins"]:
        manifest = ROOT / entry["source"] / ".claude-plugin" / "plugin.json"
        expected[entry["name"]] = json.loads(manifest.read_text(encoding="utf-8"))["version"]
    assert rows == expected
