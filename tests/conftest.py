import copy
import sys
from pathlib import Path

import pytest

# The engine is bundled inside the skill directory. pyproject sets this on the
# path too; doing it here as well keeps `pytest tests/...` working when invoked
# without the project config (e.g. from an editor).
ENGINE = Path(__file__).resolve().parents[1] / ".claude/skills/map-new-product/scripts"
if str(ENGINE) not in sys.path:
    sys.path.insert(0, str(ENGINE))

from version_scoper import spec as spec_mod  # noqa: E402

DEMO = ENGINE / "version_scoper" / "data" / "demo.yaml"


@pytest.fixture
def demo_product():
    return spec_mod.load(DEMO)


@pytest.fixture
def make_product():
    """Build a small product from overrides, so tests state only what they mean."""

    base = {
        "product": {"name": "Widget", "goal": "Ship a widget."},
        "constraints": {
            "start_date": "2026-01-05",
            "release_cadence_weeks": 4,
            "focus_factor": 1.0,
            "horizon_versions": 3,
            "team": [{"role": "Engineer", "count": 1, "allocation": 1.0}],
        },
        "capabilities": [],
    }

    def _make(capabilities, **overrides):
        raw = copy.deepcopy(base)
        raw["capabilities"] = copy.deepcopy(capabilities)
        for key, value in overrides.items():
            if key in raw and isinstance(raw[key], dict) and isinstance(value, dict):
                raw[key].update(value)
            else:
                raw[key] = value
        return spec_mod.parse(raw)

    return _make
