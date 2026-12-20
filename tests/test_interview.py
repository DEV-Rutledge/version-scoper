"""The interactive intake path.

Answers are keyed by prompt text rather than by position, so the test asserts
behaviour rather than the exact order of questions.
"""

import re

import pytest

from version_scoper import interview, spec as spec_mod
from version_scoper.interview import InterviewAborted

ANSI = re.compile(r"\033\[[0-9;]*m")

# Each key is matched against the prompt; values are consumed in order, and the
# last value repeats. Anything unmatched accepts the default (empty input).
SCRIPT = {
    "Product name": ["Nimbus Notes"],
    "One-line description": ["Shared notes for field service crews"],
    "Problem being solved": ["Crews retype paper notes every night."],
    "Goal this versioning map must achieve": ["Cut end-of-day admin to under 10 minutes."],
    "Stakeholders": ["Head of Ops, VP Engineering"],
    "Add a persona?": ["y"],
    "Add another persona?": ["n"],
    "Persona name": ["Crew Lead"],
    "What is their context?": ["Phone-only, gloves on."],
    "Add a success metric?": ["y"],
    "Add another success metric?": ["n"],
    "Metric": ["End-of-day admin minutes"],
    "Baseline today": ["40 min"],
    "Target": ["under 10 min"],
    "Add a team role?": ["y"],
    "Add another team role?": ["n"],
    "Role": ["Senior Engineer"],
    "  How many": ["2"],  # indented => the team-size prompt, not the release count
    "Add a data source or integration?": ["y"],
    "Add another data source or integration?": ["n"],
    "Add a quality gate?": ["n"],
    "Add a capability?": ["y"],
    "Add another capability?": ["y", "n"],
    "Capability name": ["Offline note capture", "Photo attachments"],
    "MoSCoW tier": ["must", "should"],
    "Effort in person-weeks": ["5", "3"],
    "Is this a spike": ["n"],
    "Set advanced scoring inputs?": ["n"],
    "depends on": ["", "offline-note-capture"],
    "Add a risk?": ["n"],
    "Name": ["Dispatch system"],
    "Planning start date": ["2026-10-05"],
    "How many releases": ["3"],
}


@pytest.fixture
def scripted(monkeypatch):
    remaining = {k: list(v) for k, v in SCRIPT.items()}

    def fake_input(prompt=""):
        plain = ANSI.sub("", str(prompt))
        for key, answers in remaining.items():
            if key in plain:
                return answers.pop(0) if len(answers) > 1 else answers[0]
        return ""  # accept the default / end a multiline block

    monkeypatch.setattr("builtins.input", fake_input)
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("sys.stdout.isatty", lambda: False)
    return remaining


def test_interview_produces_a_valid_spec(scripted):
    product = interview.run()
    validated = spec_mod.parse(spec_mod.to_dict(product))

    assert validated.name == "Nimbus Notes"
    assert validated.goal.startswith("Cut end-of-day admin")
    assert [p.name for p in validated.personas] == ["Crew Lead"]
    assert [m.name for m in validated.metrics] == ["End-of-day admin minutes"]
    assert [c.name for c in validated.capabilities] == [
        "Offline note capture", "Photo attachments"
    ]
    assert validated.capabilities[0].moscow == "must"
    assert validated.capabilities[0].effort == 5
    assert validated.constraints.start_date.isoformat() == "2026-10-05"
    assert validated.constraints.horizon_versions == 3
    assert validated.constraints.fte == 2


def test_interview_links_dependencies_after_all_ids_exist(scripted):
    product = interview.run()
    photos = next(c for c in product.capabilities if c.name == "Photo attachments")
    assert photos.depends_on == ["offline-note-capture"]


def test_interview_builds_documents_from_its_own_answers(scripted, tmp_path):
    from version_scoper import build_map

    product = spec_mod.parse(spec_mod.to_dict(interview.run()))
    result = build_map(product, outdir=tmp_path)
    assert (tmp_path / "Nimbus Notes").is_dir()
    assert all(f.exists() for f in result.files)


def test_interview_refuses_a_non_interactive_stdin(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False)
    with pytest.raises(InterviewAborted, match="interactive terminal"):
        interview.run()


def test_ctrl_c_aborts_cleanly(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True)
    monkeypatch.setattr("sys.stdout.isatty", lambda: False)

    def interrupt(prompt=""):
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)
    with pytest.raises(InterviewAborted):
        interview.run()


def test_numeric_prompts_reject_junk_and_reask(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdout.isatty", lambda: False)
    answers = iter(["not a number", "999", "4"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert interview.ask_float("Effort", 3, 1, 10) == 4
    assert "between 1 and 10" in capsys.readouterr().out


def test_required_prompts_reask_until_answered(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdout.isatty", lambda: False)
    answers = iter(["", "  ", "Finally"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert interview.ask("Name", required=True) == "Finally"
    assert "required" in capsys.readouterr().out
