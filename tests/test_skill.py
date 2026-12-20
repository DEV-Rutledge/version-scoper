"""The skill itself: its entry point, its bundled files, and its documented contract.

These tests guard the seams between SKILL.md and the engine. If the skill tells
Claude to run a command, that command has to work from an arbitrary directory
with nothing installed.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parents[1] / ".claude/skills/map-new-product"
ENTRY = SKILL / "scripts" / "build_map.py"
SKILL_MD = SKILL / "SKILL.md"


def run(*args, cwd):
    return subprocess.run(
        [sys.executable, str(ENTRY), *args], capture_output=True, text=True, encoding="utf-8", cwd=cwd
    )


# --- packaging --------------------------------------------------------------


def test_skill_files_are_present():
    assert SKILL_MD.is_file()
    assert ENTRY.is_file()
    assert (SKILL / "scripts" / "version_scoper" / "__init__.py").is_file()
    assert (SKILL / "scripts" / "version_scoper" / "data" / "starter.yaml").is_file()


def test_skill_is_self_contained():
    """Nothing in the skill may reach outside its own directory."""
    for path in SKILL.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        assert "parents[1] /" not in text or "skills" not in text, (
            f"{path} appears to reference a path outside the skill directory"
        )


# --- frontmatter ------------------------------------------------------------


def test_frontmatter_is_well_formed():
    text = SKILL_MD.read_text(encoding="utf-8")
    assert text.startswith("---\n"), "SKILL.md must open with YAML frontmatter"
    end = text.index("\n---\n", 3)
    front = text[4:end]

    name = re.search(r"^name:\s*(.+)$", front, re.M)
    description = re.search(r"^description:\s*(.+)$", front, re.M)
    assert name and name.group(1).strip() == "map-new-product"
    assert description, "a description is required for the skill to be discoverable"
    # The description is what the model matches against; it must say both what
    # the skill does and when to reach for it.
    assert len(description.group(1)) > 80


def test_documented_commands_match_the_entry_point():
    """Every `build_map.py <subcommand>` in SKILL.md must be a real subcommand."""
    documented = set(
        re.findall(r"""build_map\.py["']?\s+([a-z-]+)""", SKILL_MD.read_text(encoding="utf-8"))
    )
    assert documented, "SKILL.md should show how to invoke the engine"
    help_text = run("--help", cwd=SKILL).stdout
    for command in documented:
        assert command in help_text, f"SKILL.md documents unknown subcommand {command!r}"


# --- the entry point --------------------------------------------------------


def test_entry_point_runs_from_an_unrelated_directory(tmp_path):
    """The skill runs from wherever the user's product lives, not from the repo."""
    proc = run("--version", cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert "version-scoper" in proc.stdout


def test_entry_point_builds_a_map_with_nothing_installed(tmp_path):
    spec = tmp_path / "spec.yaml"
    spec.write_text(
        """
product:
  name: Skill Test
  goal: Prove the skill entry point builds documents.
constraints:
  team: [{role: Engineer, count: 2}]
capabilities:
  - {id: core, name: The core thing, moscow: must, effort: 4}
  - {id: extra, name: A later thing, moscow: should, effort: 3, depends_on: [core]}
""",
        encoding="utf-8",
    )
    proc = run("build", str(spec), "-o", str(tmp_path), cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr

    folder = tmp_path / "Skill Test"
    assert folder.is_dir()
    assert sorted(f.name for f in folder.iterdir()) == [
        "skill-test-roadmap.json",
        "skill-test-spec.yaml",
        "skill-test-versioning-map.md",
        "skill-test-versioning-map.pdf",
    ]
    assert (folder / "skill-test-versioning-map.pdf").read_bytes().startswith(b"%PDF-")


def test_entry_point_reports_spec_errors_for_the_model_to_act_on(tmp_path):
    bad = tmp_path / "spec.yaml"
    bad.write_text("product: {name: X, goal: Y}\ncapabilities: []\n", encoding="utf-8")
    proc = run("validate", str(bad), cwd=tmp_path)
    assert proc.returncode == 2
    assert "at least one capability" in proc.stderr


def test_starter_template_is_valid(tmp_path):
    proc = run("init", "-o", str(tmp_path / "spec.yaml"), cwd=tmp_path)
    assert proc.returncode == 0, proc.stderr
    assert run("validate", str(tmp_path / "spec.yaml"), cwd=tmp_path).returncode == 0


# --- tracking contract ------------------------------------------------------


@pytest.mark.parametrize("status", ["planned", "in-progress", "shipped", "cancelled"])
def test_version_status_round_trips_into_the_documents(tmp_path, status):
    """Tracking state lives in the spec so that regenerating preserves it."""
    spec = tmp_path / "spec.yaml"
    spec.write_text(
        f"""
product:
  name: Tracked
  goal: Prove tracking state survives a rebuild.
versions:
  - {{label: v1.0, kind: mvp, status: {status}}}
capabilities:
  - {{id: core, name: Core, moscow: must, effort: 2}}
""",
        encoding="utf-8",
    )
    assert run("build", str(spec), "-o", str(tmp_path), cwd=tmp_path).returncode == 0
    md = (tmp_path / "Tracked" / "tracked-versioning-map.md").read_text(encoding="utf-8")
    assert "### Version markers" in md
    assert status.replace("-", " ").capitalize() in md
    # Exit criteria are checkboxes so a release can be tracked to done.
    assert "- [ ] " in md
