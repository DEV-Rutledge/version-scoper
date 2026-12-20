"""Scoring and allocation behaviour — the part that has to be defensible."""

import pytest

from version_scoper import scoring
from version_scoper.models import Capability
from version_scoper.planner import (
    PlanError,
    build_ladder,
    plan_roadmap,
    topological_layers,
)


def cap(cid, **kw):
    base = {"id": cid, "name": cid.title(), "moscow": "must", "effort": 4}
    base.update(kw)
    return base


def where(roadmap, cap_id):
    for plan in roadmap.releases:
        if cap_id in plan.capability_ids:
            return plan.label
    return None


# --- dependency graph -------------------------------------------------------


def test_topological_layers_measure_chain_depth():
    caps = [
        Capability(id="a", name="A"),
        Capability(id="b", name="B", depends_on=["a"]),
        Capability(id="c", name="C", depends_on=["b"]),
        Capability(id="d", name="D"),
    ]
    layers = topological_layers(caps)
    assert layers == {"a": 0, "b": 1, "c": 2, "d": 0}


def test_dependency_cycle_is_reported_with_the_path():
    caps = [
        Capability(id="a", name="A", depends_on=["b"]),
        Capability(id="b", name="B", depends_on=["a"]),
    ]
    with pytest.raises(PlanError, match="Dependency cycle detected"):
        topological_layers(caps)


def test_planner_rejects_cyclic_specs(make_product):
    product = make_product([
        cap("a", depends_on=["b"]),
        cap("b", depends_on=["a"]),
    ])
    with pytest.raises(PlanError, match="cycle"):
        plan_roadmap(product)


# --- scoring ----------------------------------------------------------------


def test_rice_rewards_cheap_high_reach_work():
    cheap = Capability(id="c", name="C", value=8, reach=100, confidence=0.9, effort=2)
    dear = Capability(id="d", name="D", value=8, reach=100, confidence=0.9, effort=20)
    assert scoring.rice(cheap) > scoring.rice(dear)


def test_wsjf_rewards_urgency():
    urgent = Capability(id="u", name="U", value=5, time_criticality=10, effort=4)
    patient = Capability(id="p", name="P", value=5, time_criticality=1, effort=4)
    assert scoring.wsjf(urgent) > scoring.wsjf(patient)


def test_scores_are_normalized_and_ranked():
    caps = [
        Capability(id="a", name="A", value=10, reach=100, effort=1),
        Capability(id="b", name="B", value=2, reach=10, effort=20),
    ]
    cards = scoring.score_all(caps)
    assert cards["a"].composite == pytest.approx(100.0)
    assert cards["b"].composite == pytest.approx(0.0)
    assert cards["a"].rank == 1 and cards["b"].rank == 2


def test_flat_portfolio_does_not_normalize_to_zero():
    caps = [Capability(id=x, name=x) for x in "abc"]
    cards = scoring.score_all(caps)
    assert all(c.composite == 100.0 for c in cards.values())


# --- allocation -------------------------------------------------------------


def test_dependencies_never_ship_before_their_prerequisites(make_product):
    product = make_product([
        cap("base", effort=4),
        cap("mid", effort=4, depends_on=["base"]),
        cap("top", effort=4, depends_on=["mid"]),
    ])
    roadmap = plan_roadmap(product)
    labels = [r.label for r in roadmap.releases]
    order = {c: labels.index(where(roadmap, c)) for c in ("base", "mid", "top")}
    assert order["base"] <= order["mid"] <= order["top"]


def test_capacity_is_not_exceeded(make_product):
    product = make_product([cap(f"c{i}", effort=3) for i in range(12)])
    roadmap = plan_roadmap(product)
    for plan in roadmap.releases:
        assert plan.committed <= plan.capacity + 1e-9


def test_must_have_outranks_a_higher_scoring_should(make_product):
    product = make_product([
        cap("dull-must", moscow="must", effort=4, value=2, reach=10, confidence=0.5),
        cap("shiny-should", moscow="should", effort=4, value=10, reach=100, confidence=1.0),
    ])
    roadmap = plan_roadmap(product)
    labels = [r.label for r in roadmap.releases]
    assert roadmap.scores["shiny-should"].rank < roadmap.scores["dull-must"].rank
    assert labels.index(where(roadmap, "dull-must")) <= labels.index(
        where(roadmap, "shiny-should")
    )


def test_wont_have_items_are_excluded_not_scheduled(make_product):
    product = make_product([cap("keep"), cap("drop", moscow="wont")])
    roadmap = plan_roadmap(product)
    assert where(roadmap, "drop") is None
    assert [d.capability_id for d in roadmap.excluded] == ["drop"]


def test_mvp_admits_only_must_have_work(make_product):
    product = make_product([
        cap("core", moscow="must", effort=2),
        cap("nice", moscow="should", effort=2, value=10, reach=100),
    ])
    roadmap = plan_roadmap(product)
    mvp = next(r for r in roadmap.releases if r.kind == "mvp")
    assert "core" in mvp.capability_ids
    assert "nice" not in mvp.capability_ids


def test_spikes_pull_a_prototype_release_to_the_front(make_product):
    product = make_product([cap("risky", spike=True, effort=2), cap("normal", effort=2)])
    roadmap = plan_roadmap(product)
    assert roadmap.releases[0].kind == "prototype"
    assert roadmap.releases[0].capability_ids == ["risky"]


def test_no_prototype_release_when_nothing_is_risky(make_product):
    product = make_product([cap("calm", risk=1), cap("also-calm", risk=2)])
    roadmap = plan_roadmap(product)
    assert roadmap.releases[0].kind == "mvp"


def test_risky_could_have_does_not_consume_prototype_capacity(make_product):
    """A prototype de-risks work that will be built, not work that was deferred."""
    product = make_product([
        cap("must-spike", spike=True, effort=2),
        cap("risky-maybe", moscow="could", risk=5, effort=2),
    ])
    roadmap = plan_roadmap(product)
    assert roadmap.releases[0].capability_ids == ["must-spike"]


def test_pinned_capability_lands_where_it_was_pinned(make_product):
    product = make_product(
        [cap("late", moscow="could", effort=2, pin="v1.0"), cap("early", effort=2)],
        versions=[
            {"label": "v1.0", "kind": "mvp"},
            {"label": "v2.0", "kind": "expand"},
        ],
    )
    roadmap = plan_roadmap(product)
    assert where(roadmap, "late") == "v1.0"


def test_deferred_capability_records_why(make_product):
    product = make_product(
        [cap("big", effort=40), cap("small", effort=1)],
        constraints={"horizon_versions": 1},
        versions=[{"label": "v1.0", "kind": "mvp"}],
    )
    roadmap = plan_roadmap(product)
    reasons = {d.capability_id: d.reason for d in roadmap.beyond_horizon}
    assert "big" in reasons
    assert "capacity cut line" in reasons["big"]


def test_release_windows_follow_the_cadence(make_product):
    product = make_product([cap("a", effort=1)])
    roadmap = plan_roadmap(product)
    first, second = roadmap.releases[0], roadmap.releases[1]
    assert first.start_date.isoformat() == "2026-01-05"
    assert second.start_date > first.end_date


def test_undated_specs_plan_without_dates(make_product):
    product = make_product([cap("a", effort=1)], constraints={"start_date": None})
    roadmap = plan_roadmap(product)
    assert all(r.start_date is None for r in roadmap.releases)


# --- ladder -----------------------------------------------------------------


def test_declared_ladder_is_respected(make_product):
    product = make_product(
        [cap("a", effort=1)],
        versions=[
            {"label": "alpha", "kind": "mvp", "weeks": 2},
            {"label": "beta", "kind": "expand"},
        ],
    )
    ladder = build_ladder(product)
    assert [v.label for v in ladder] == ["alpha", "beta"]
    assert ladder[0].weeks == 2


def test_horizon_longer_than_the_canned_ladder_still_extends(make_product):
    product = make_product([cap("a", effort=1)], constraints={"horizon_versions": 8})
    assert len(build_ladder(product)) == 8


# --- advisories -------------------------------------------------------------


def test_must_have_slipping_past_the_mvp_raises_an_advisory(make_product):
    product = make_product([
        cap("a", effort=4), cap("b", effort=4), cap("c", effort=4), cap("d", effort=4),
    ])
    roadmap = plan_roadmap(product)
    assert any("slipped past the MVP" in w for w in roadmap.warnings)


def test_missing_metrics_raise_an_advisory(make_product):
    roadmap = plan_roadmap(make_product([cap("a", effort=1)]))
    assert any("No success metrics" in w for w in roadmap.warnings)


def test_demo_plan_is_internally_consistent(demo_product):
    roadmap = plan_roadmap(demo_product)
    scheduled = [cid for r in roadmap.releases for cid in r.capability_ids]
    assert len(scheduled) == len(set(scheduled)), "a capability was scheduled twice"
    deferred = {d.capability_id for d in roadmap.beyond_horizon}
    excluded = {d.capability_id for d in roadmap.excluded}
    assert set(scheduled) | deferred | excluded == {c.id for c in demo_product.capabilities}
    assert not (set(scheduled) & deferred)


def test_a_deep_must_outranks_a_shallow_should(make_product):
    """Tier beats depth.

    Regression: ordering by dependency layer first let shallow should-haves take
    the capacity a committed must-have needed, pushing the must-have a whole
    release later than the plan required.
    """
    product = make_product(
        [
            cap("base", moscow="must", effort=2),
            cap("deep-must", moscow="must", effort=2, depends_on=["base"]),
            cap("shallow-should", moscow="should", effort=2, value=10, reach=100),
        ],
        constraints={"release_cadence_weeks": 4, "focus_factor": 1.0},
        versions=[{"label": "v1.0", "kind": "mvp"}, {"label": "v1.1", "kind": "iterate"}],
    )
    roadmap = plan_roadmap(product)
    labels = [r.label for r in roadmap.releases]
    assert labels.index(where(roadmap, "deep-must")) <= labels.index(
        where(roadmap, "shallow-should")
    )


def test_a_dependency_still_precedes_its_dependent_in_the_same_release(make_product):
    """Depth still orders work inside a tier, so both can land together."""
    product = make_product(
        [
            cap("dependent", moscow="must", effort=2, depends_on=["prerequisite"]),
            cap("prerequisite", moscow="must", effort=2),
        ],
        versions=[{"label": "v1.0", "kind": "mvp"}],
    )
    roadmap = plan_roadmap(product)
    scope = roadmap.releases[0].capability_ids
    assert scope.index("prerequisite") < scope.index("dependent")
