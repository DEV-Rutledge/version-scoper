"""CLI surface: exit codes, arguments and the messages users actually see."""

import json

import pytest

from version_scoper.cli import DATA, main


def test_demo_builds_end_to_end(tmp_path, capsys):
    assert main(["demo", "-o", str(tmp_path)]) == 0
    folder = tmp_path / "Atlas Dispatch"
    assert folder.is_dir()
    assert (folder / "atlas-dispatch-versioning-map.pdf").exists()
    out = capsys.readouterr().out
    assert "versioning map built" in out
    assert "Files" in out


def test_build_from_a_spec_file(tmp_path):
    assert main(["build", str(DATA / "demo.yaml"), "-o", str(tmp_path)]) == 0
    payload = json.loads(
        (tmp_path / "Atlas Dispatch" / "atlas-dispatch-roadmap.json").read_text(encoding="utf-8")
    )
    assert payload["product"]["slug"] == "atlas-dispatch"


def test_build_accepts_a_folder_override(tmp_path):
    assert main(
        ["build", str(DATA / "demo.yaml"), "-o", str(tmp_path), "--folder", "Custom"]
    ) == 0
    assert (tmp_path / "Custom").is_dir()


def test_build_accepts_a_format_subset(tmp_path):
    assert main(["build", str(DATA / "demo.yaml"), "-o", str(tmp_path), "-f", "md,json"]) == 0
    suffixes = sorted(p.suffix for p in (tmp_path / "Atlas Dispatch").iterdir())
    assert suffixes == [".json", ".md"]


def test_unknown_format_is_rejected(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(["build", str(DATA / "demo.yaml"), "-o", str(tmp_path), "-f", "docx"])
    assert exc.value.code == 2


def test_init_writes_a_starter_spec(tmp_path, capsys):
    dest = tmp_path / "spec.yaml"
    assert main(["init", "-o", str(dest)]) == 0
    assert "product:" in dest.read_text(encoding="utf-8")
    # The starter must itself be a buildable spec once the placeholders stand.
    assert main(["validate", str(dest)]) == 0


def test_init_refuses_to_clobber(tmp_path, capsys):
    dest = tmp_path / "spec.yaml"
    dest.write_text("keep me")
    assert main(["init", "-o", str(dest)]) == 1
    assert dest.read_text(encoding="utf-8") == "keep me"
    assert main(["init", "-o", str(dest), "--force"]) == 0
    assert dest.read_text(encoding="utf-8") != "keep me"


def test_validate_reports_advisories(capsys):
    assert main(["validate", str(DATA / "demo.yaml")]) == 0
    out = capsys.readouterr().out
    assert "valid" in out
    assert "!" in out  # the demo deliberately trips an advisory


def test_validate_reports_a_bad_spec(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text("product:\n  name: X\n")
    assert main(["validate", str(bad)]) == 2
    assert "error:" in capsys.readouterr().err


def test_invalid_yaml_is_reported_cleanly(tmp_path, capsys):
    bad = tmp_path / "bad.yaml"
    bad.write_text("product: [unclosed\n")
    assert main(["validate", str(bad)]) == 2
    assert "invalid YAML" in capsys.readouterr().err


def test_no_command_exits_with_usage():
    with pytest.raises(SystemExit) as exc:
        main([])
    assert exc.value.code == 2


def test_version_flag():
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0


def test_interview_requires_a_terminal(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    assert main(["interview"]) == 130
    assert "interactive terminal" in capsys.readouterr().err
