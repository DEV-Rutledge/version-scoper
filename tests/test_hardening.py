"""Fixes made before the first public release (docs/security-review.md)."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

from version_scoper.builder import safe_folder_name

ENTRY = Path(__file__).resolve().parents[1] / ".claude/skills/map-new-product/scripts/build_map.py"


@pytest.mark.parametrize("name", ["CON", "nul", "Com1", "lpt9", "aux.txt"])
def test_windows_reserved_names_get_a_safe_folder(name):
    folder = safe_folder_name(name)
    assert folder.lower() != name.lower()
    assert folder.startswith(name)


@pytest.mark.parametrize(
    "name,expected",
    [
        ("../../etc", "-..-etc"),
        ("a/b\\c", "a-b-c"),
        ("  ..  ", "product"),
        ("", "product"),
        ("Playtest", "Playtest"),
    ],
)
def test_folder_names_never_escape_the_output_folder(name, expected):
    folder = safe_folder_name(name)
    assert folder == expected
    assert "/" not in folder and "\\" not in folder


def test_very_long_names_are_capped():
    assert len(safe_folder_name("x" * 500)) <= 100


def test_cli_does_not_crash_on_a_legacy_windows_console(tmp_path):
    """The summary prints bar characters; a cp1252 console used to raise UnicodeEncodeError."""
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    proc = subprocess.run(
        [sys.executable, str(ENTRY), "demo", "-o", str(tmp_path)],
        capture_output=True, cwd=tmp_path, env=env,
    )
    assert proc.returncode == 0, proc.stderr.decode("utf-8", "replace")
    assert any(tmp_path.rglob("*.pdf"))
