"""Spec parsing, validation and round-tripping."""

import copy

import pytest

from version_scoper import spec as spec_mod
from version_scoper.spec import SpecError

MINIMAL = {
    "product": {"name": "Test Product", "goal": "Prove the thing works."},
    "capabilities": [{"id": "a", "name": "Alpha", "moscow": "must", "effort": 3}],
}


def test_minimal_spec_parses():
    product = spec_mod.parse(copy.deepcopy(MINIMAL))
    assert product.name == "Test Product"
    assert product.slug == "test-product"
    assert len(product.capabilities) == 1
    # Defaults fill in a usable team rather than producing zero capacity.
    assert product.constraints.fte > 0


def test_name_is_required():
    raw = copy.deepcopy(MINIMAL)
    raw["product"].pop("name")
    with pytest.raises(SpecError, match="product.name is required"):
        spec_mod.parse(raw)


def test_goal_is_required():
    raw = copy.deepcopy(MINIMAL)
    raw["product"].pop("goal")
    with pytest.raises(SpecError, match="product.goal is required"):
        spec_mod.parse(raw)


def test_capabilities_are_required():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"] = []
    with pytest.raises(SpecError, match="at least one capability"):
        spec_mod.parse(raw)


def test_unknown_section_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capablities"] = []  # typo
    with pytest.raises(SpecError, match="unknown section"):
        spec_mod.parse(raw)


def test_unknown_capability_field_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"][0]["efort"] = 3
    with pytest.raises(SpecError, match="unknown field"):
        spec_mod.parse(raw)


def test_duplicate_ids_are_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"].append({"id": "a", "name": "Alpha again"})
    with pytest.raises(SpecError, match="duplicate id"):
        spec_mod.parse(raw)


def test_dangling_dependency_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"][0]["depends_on"] = ["ghost"]
    with pytest.raises(SpecError, match="unknown capability 'ghost'"):
        spec_mod.parse(raw)


def test_self_dependency_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"][0]["depends_on"] = ["a"]
    with pytest.raises(SpecError, match="depends on itself"):
        spec_mod.parse(raw)


def test_dangling_data_reference_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"][0]["data"] = ["nope"]
    with pytest.raises(SpecError, match="unknown data source"):
        spec_mod.parse(raw)


def test_out_of_range_score_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"][0]["value"] = 42
    with pytest.raises(SpecError, match="outside the allowed range"):
        spec_mod.parse(raw)


def test_bad_moscow_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["capabilities"][0]["moscow"] = "maybe"
    with pytest.raises(SpecError, match="not one of"):
        spec_mod.parse(raw)


def test_future_schema_version_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["schema_version"] = 99
    with pytest.raises(SpecError, match="newer than this tool supports"):
        spec_mod.parse(raw)


def test_bad_date_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["constraints"] = {"start_date": "next tuesday"}
    with pytest.raises(SpecError, match="YYYY-MM-DD"):
        spec_mod.parse(raw)


def test_pin_to_unknown_version_is_rejected():
    raw = copy.deepcopy(MINIMAL)
    raw["versions"] = [{"label": "v1.0"}]
    raw["capabilities"][0]["pin"] = "v9.9"
    with pytest.raises(SpecError, match="pinned to unknown version"):
        spec_mod.parse(raw)


def test_round_trip_is_stable(demo_product):
    once = spec_mod.to_dict(demo_product)
    twice = spec_mod.to_dict(spec_mod.parse(copy.deepcopy(once)))
    assert once == twice


def test_yaml_round_trip_reloads(tmp_path, demo_product):
    path = tmp_path / "spec.yaml"
    path.write_text(spec_mod.dump_yaml(demo_product), encoding="utf-8")
    reloaded = spec_mod.load(path)
    assert reloaded.name == demo_product.name
    assert len(reloaded.capabilities) == len(demo_product.capabilities)


def test_missing_file_raises():
    with pytest.raises(SpecError, match="not found"):
        spec_mod.load("/nonexistent/spec.yaml")
