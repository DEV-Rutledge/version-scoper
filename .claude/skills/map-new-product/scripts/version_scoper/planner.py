"""The scoping engine: turns a validated product spec into a versioning map.

Allocation is deliberately deterministic and explainable. Every capability that
does *not* make a release records why, because the cut line is the part of a
roadmap people actually argue about.

Ordering rules, applied in this order:

1. **MoSCoW tier** — a ``must`` outranks a ``should`` regardless of score or of
   how deep in the dependency graph it sits.
2. **Dependency layer** — inside a tier, prerequisites are considered first, so
   that a dependency and its dependent can land in the same release.
3. **Composite score** — RICE/WSJF blend breaks remaining ties.
4. **Capacity** — greedy first-fit against the release's person-week budget.

Nothing ships before what it depends on: that is enforced separately, by
skipping any capability whose dependencies are not already committed to this
release or an earlier one.

Release archetypes gate what is even eligible: a prototype only admits the
risk-burndown closure, an MVP only admits ``must`` work (plus leftover-capacity
fill), and later releases admit everything remaining.
"""

from __future__ import annotations

from datetime import timedelta

from .models import (
    DEFAULT_LADDER,
    Capability,
    Deferral,
    Product,
    ReleasePlan,
    Roadmap,
    ScoreCard,
    VersionSpec,
)
from .scoring import score_all

TIER_BY_KIND = {
    "prototype": {"must", "should", "could"},  # gated further by the spike closure
    "mvp": {"must"},
    "iterate": {"must", "should"},
    "expand": {"must", "should", "could"},
    "scale": {"must", "should", "could"},
}

KIND_GATE = {
    "prototype": "A written go / no-go decision exists for every assumption this release "
                 "set out to test.",
    "mvp": "The product goal is demonstrable end to end in production, by a real user, "
           "without manual intervention.",
    "iterate": "Adoption and quality signals from the previous release are addressed; "
               "no regression in committed gates.",
    "expand": "New segment or job is served end to end without degrading the core flow.",
    "scale": "Operational load is served within cost and reliability targets at the "
             "stated growth multiple.",
}

KIND_GOAL = {
    "prototype": "Retire the assumptions that could invalidate the build before the build "
                 "is funded.",
    "mvp": "Deliver the smallest coherent slice that achieves the product goal.",
    "iterate": "Convert first usage into retention: close the gaps the MVP exposed.",
    "expand": "Broaden reach into adjacent jobs, personas or segments.",
    "scale": "Make the product cheap, fast and boring to operate at volume.",
}


class PlanError(ValueError):
    """Raised when the spec cannot be turned into a coherent plan."""


# --- dependency graph -------------------------------------------------------


def topological_layers(capabilities: list[Capability]) -> dict[str, int]:
    """Assign each capability a depth = longest dependency chain behind it.

    Raises :class:`PlanError` with the offending path if the graph has a cycle.
    """
    by_id = {c.id: c for c in capabilities}
    layer: dict[str, int] = {}
    visiting: list[str] = []
    state: dict[str, int] = {}  # 0 unvisited, 1 visiting, 2 done

    def visit(cap_id: str) -> int:
        mark = state.get(cap_id, 0)
        if mark == 2:
            return layer[cap_id]
        if mark == 1:
            cycle = visiting[visiting.index(cap_id):] + [cap_id]
            raise PlanError("Dependency cycle detected: " + " -> ".join(cycle))
        state[cap_id] = 1
        visiting.append(cap_id)
        depth = 0
        for dep in by_id[cap_id].depends_on:
            if dep in by_id:
                depth = max(depth, visit(dep) + 1)
        visiting.pop()
        state[cap_id] = 2
        layer[cap_id] = depth
        return depth

    for cap in capabilities:
        visit(cap.id)
    return layer


def _dependency_closure(seed_ids: set[str], capabilities: list[Capability]) -> set[str]:
    by_id = {c.id: c for c in capabilities}
    out: set[str] = set()
    stack = list(seed_ids)
    while stack:
        cid = stack.pop()
        if cid in out or cid not in by_id:
            continue
        out.add(cid)
        stack.extend(by_id[cid].depends_on)
    return out


# --- release ladder ---------------------------------------------------------


def build_ladder(product: Product) -> list[VersionSpec]:
    """Use the author's declared ladder, or synthesize a sensible one."""
    if product.versions:
        ladder = []
        for i, v in enumerate(product.versions):
            fallback = DEFAULT_LADDER[min(i, len(DEFAULT_LADDER) - 1)]
            ladder.append(
                VersionSpec(
                    label=v.label,
                    name=v.name or fallback[1],
                    kind=v.kind if v.kind in TIER_BY_KIND else fallback[2],
                    weeks=v.weeks,
                    goal=v.goal,
                    status=v.status,
                )
            )
        return ladder

    horizon = max(1, product.constraints.horizon_versions)
    needs_prototype = any(
        c.spike or c.risk >= 4 for c in product.capabilities
    ) or any(r.exposure >= 15 for r in product.risks)

    base = list(DEFAULT_LADDER)
    if not needs_prototype:
        base = base[1:]

    ladder = [VersionSpec(label=lb, name=nm, kind=kd) for lb, nm, kd in base[:horizon]]
    # Extend past the canned ladder if a long horizon was requested.
    major = 4
    while len(ladder) < horizon:
        ladder.append(VersionSpec(label=f"v{major}.0", name="Scale & Efficiency", kind="scale"))
        major += 1
    return ladder


def _release_weeks(spec: VersionSpec, product: Product) -> int:
    if spec.weeks:
        return spec.weeks
    cadence = product.constraints.release_cadence_weeks
    # Prototypes are timeboxed: they exist to answer questions, not to build.
    return max(1, round(cadence / 2)) if spec.kind == "prototype" else cadence


# --- allocation -------------------------------------------------------------


def _eligible(cap: Capability, plan: ReleasePlan, prototype_pool: set[str]) -> tuple[bool, str]:
    if cap.moscow == "wont":
        return False, "excluded by MoSCoW (won't have this horizon)"
    if plan.kind == "prototype" and cap.id not in prototype_pool:
        return False, f"not part of the {plan.label} risk-burndown closure"
    if cap.moscow not in TIER_BY_KIND.get(plan.kind, {"must", "should", "could"}):
        admits = ", ".join(sorted(TIER_BY_KIND[plan.kind]))
        return False, f"{plan.label} ({plan.kind}) only admits {admits} work"
    return True, ""


def plan_roadmap(product: Product) -> Roadmap:
    """Allocate every capability to a release (or explain why it did not land)."""
    caps = product.capabilities
    layers = topological_layers(caps)
    scores: dict[str, ScoreCard] = score_all(caps)
    by_id = {c.id: c for c in caps}
    ladder = build_ladder(product)
    warnings: list[str] = []

    releases: list[ReleasePlan] = []
    cursor = product.constraints.start_date
    for spec in ladder:
        weeks = _release_weeks(spec, product)
        plan = ReleasePlan(
            label=spec.label,
            name=spec.name or spec.label,
            kind=spec.kind,
            weeks=weeks,
            capacity=product.constraints.capacity_person_weeks(weeks),
            goal=spec.goal or KIND_GOAL.get(spec.kind, ""),
            status=spec.status,
        )
        if cursor:
            plan.start_date = cursor
            plan.end_date = cursor + timedelta(weeks=weeks) - timedelta(days=1)
            cursor = cursor + timedelta(weeks=weeks)
        releases.append(plan)

    labels = [r.label for r in releases]
    # A prototype exists to de-risk work that is actually going to be built, so
    # the closure is seeded only from committed tiers — a risky "could" item is
    # not a reason to spend prototype capacity.
    prototype_pool = _dependency_closure(
        {c.id for c in caps if (c.spike or c.risk >= 4) and c.moscow in ("must", "should")},
        caps,
    )

    assigned: dict[str, str] = {}  # capability id -> release label
    excluded = [
        Deferral(c.id, "Marked won't-have for this horizon")
        for c in caps if c.moscow == "wont"
    ]

    # Pinned capabilities are honoured first: an explicit human decision beats
    # the scoring model, even when it breaks the capacity budget.
    for cap in caps:
        if cap.pin and cap.moscow != "wont":
            if cap.pin not in labels:
                warnings.append(
                    f"{cap.id}: pinned to {cap.pin}, which is not in the release ladder — ignored"
                )
                continue
            plan = next(r for r in releases if r.label == cap.pin)
            plan.capability_ids.append(cap.id)
            plan._committed += cap.effort
            assigned[cap.id] = cap.pin

    def order_key(cap: Capability) -> tuple:
        # Tier first: a must-have outranks a should-have even when it sits deeper
        # in the graph. Dependency depth then orders work *within* a tier, so that
        # a prerequisite is still considered before the thing that needs it when
        # both land in the same release. Correctness does not rest on this order —
        # the unmet-dependency check below enforces it — but the ordering is what
        # stops a shallow nice-to-have from taking a committed item's capacity.
        return (cap.moscow_rank, layers[cap.id], -scores[cap.id].composite, cap.id)

    for idx, plan in enumerate(releases):
        pending = sorted(
            (c for c in caps if c.id not in assigned and c.moscow != "wont"), key=order_key
        )
        for cap in pending:
            ok, reason = _eligible(cap, plan, prototype_pool)
            if not ok:
                plan.deferrals.append(Deferral(cap.id, reason))
                continue
            unmet = [
                d for d in cap.depends_on
                if d in by_id and (d not in assigned or labels.index(assigned[d]) > idx)
            ]
            if unmet:
                names = ", ".join(by_id[d].name for d in dict.fromkeys(unmet))
                plan.deferrals.append(Deferral(cap.id, f"blocked by dependency: {names}"))
                continue
            if plan._committed + cap.effort > plan.capacity + 1e-9:
                plan.deferrals.append(
                    Deferral(
                        cap.id,
                        f"below the capacity cut line ({cap.effort:g} pw needed, "
                        f"{plan.capacity - plan._committed:.1f} pw left)",
                    )
                )
                continue
            plan.capability_ids.append(cap.id)
            plan._committed += cap.effort
            assigned[cap.id] = plan.label

        plan.capability_ids.sort(key=lambda cid: order_key(by_id[cid]))

    beyond = [
        Deferral(
            c.id,
            _last_reason(releases, c.id) or "no capacity inside the planning horizon",
        )
        for c in caps
        if c.id not in assigned and c.moscow != "wont"
    ]

    _enrich(product, releases, assigned)
    warnings.extend(_audit(product, releases, assigned, beyond, scores))

    return Roadmap(
        product=product,
        releases=releases,
        scores=scores,
        beyond_horizon=beyond,
        excluded=excluded,
        warnings=warnings,
    )


def _last_reason(releases: list[ReleasePlan], cap_id: str) -> str:
    for plan in reversed(releases):
        for d in plan.deferrals:
            if d.capability_id == cap_id:
                return d.reason
    return ""


# --- release enrichment -----------------------------------------------------


def _sentence(text: str) -> str:
    """Terminate a fragment with exactly one full stop."""
    text = str(text).strip()
    if not text or text[-1] in ".!?":
        return text
    return text + "."


def _enrich(product: Product, releases: list[ReleasePlan], assigned: dict[str, str]) -> None:
    """Attach gates, metrics, risks and data needs to each release."""
    labels = [r.label for r in releases]
    mvp_label = next((r.label for r in releases if r.kind == "mvp"), labels[0])
    by_id = {c.id: c for c in product.capabilities}

    # Where an NFR is not explicitly dated, it becomes a gate at the first
    # release that ships a capability depending on it.
    nfr_due: dict[str, str] = {}
    for nfr in product.nfrs:
        if nfr.due in labels:
            nfr_due[nfr.id] = nfr.due
            continue
        earliest = None
        for cap in product.capabilities:
            if nfr.id in cap.nfr and cap.id in assigned:
                idx = labels.index(assigned[cap.id])
                earliest = idx if earliest is None else min(earliest, idx)
        nfr_due[nfr.id] = labels[earliest] if earliest is not None else mvp_label

    seen_data: set[str] = set()
    for plan in releases:
        caps = [by_id[cid] for cid in plan.capability_ids]

        for cap in caps:
            for ds_id in cap.data:
                if ds_id not in seen_data:
                    seen_data.add(ds_id)
                    plan.data_first_needed.append(ds_id)

        gate = KIND_GATE.get(plan.kind)
        if gate:
            plan.exit_criteria.append(gate)

        for nfr in product.nfrs:
            if nfr_due.get(nfr.id) == plan.label:
                plan.nfr_gates.append(nfr.id)
                verify = (
                    f" Verified by: {_sentence(nfr.verification)}" if nfr.verification else ""
                )
                plan.exit_criteria.append(
                    f"{nfr.name} — {_sentence(nfr.requirement)}{verify}".strip()
                )

        for metric in product.metrics:
            due = metric.due if metric.due in labels else mvp_label
            if due == plan.label:
                plan.metrics.append(metric.name)
                plan.exit_criteria.append(
                    f"{metric.name} instrumented and reported: {metric.baseline} → {metric.target}"
                )

        for risk in product.risks:
            if risk.burn_down_by == plan.label:
                plan.risks_burned.append(risk.id)
                plan.exit_criteria.append(
                    f"Risk {risk.id} retired — "
                    f"{_sentence(risk.mitigation or risk.description)}"
                )

        for ds_id in plan.data_first_needed:
            ds = next((d for d in product.data if d.id == ds_id), None)
            if ds and ds.availability in ("needs-contract", "needs-build", "unknown"):
                plan.exit_criteria.append(
                    f"Data dependency '{ds.name}' resolved ({ds.availability.replace('-', ' ')})"
                )


# --- audit ------------------------------------------------------------------


def _audit(
    product: Product,
    releases: list[ReleasePlan],
    assigned: dict[str, str],
    beyond: list[Deferral],
    scores: dict[str, ScoreCard],
) -> list[str]:
    warnings: list[str] = []
    labels = [r.label for r in releases]
    mvp = next((r for r in releases if r.kind == "mvp"), None)
    by_id = {c.id: c for c in product.capabilities}

    if mvp:
        mvp_idx = labels.index(mvp.label)
        for cap in product.capabilities:
            if cap.moscow != "must" or cap.id not in assigned:
                continue
            if labels.index(assigned[cap.id]) > mvp_idx:
                warnings.append(
                    f"Must-have '{cap.name}' slipped past the MVP to {assigned[cap.id]} — "
                    "either it is not really a must, or the MVP is under-resourced."
                )
    for d in beyond:
        cap = by_id[d.capability_id]
        if cap.moscow == "must":
            warnings.append(
                f"Must-have '{cap.name}' does not fit inside the horizon at all. "
                "Cut scope, extend the horizon, or add capacity."
            )

    for plan in releases:
        if plan.utilization > 100:
            warnings.append(
                f"{plan.label} is over-committed at {plan.utilization:.0f}% of capacity "
                f"({plan.committed:g} of {plan.capacity:g} person-weeks) — caused by pinned scope."
            )
        elif plan.capability_ids and plan.utilization < 40:
            warnings.append(
                f"{plan.label} only uses {plan.utilization:.0f}% of available capacity — "
                "pull work forward or shorten the release window."
            )
        elif not plan.capability_ids:
            warnings.append(f"{plan.label} has no capabilities allocated to it.")

        low_conf = [
            by_id[c].name for c in plan.capability_ids
            if by_id[c].confidence < 0.5 and by_id[c].effort >= 3
        ]
        if low_conf and plan.kind in ("mvp", "iterate"):
            warnings.append(
                f"{plan.label} commits low-confidence estimates: {', '.join(low_conf)}. "
                "Spike these before the release is treated as a commitment."
            )

        for ds_id in plan.data_first_needed:
            ds = next((d for d in product.data if d.id == ds_id), None)
            if ds and ds.availability != "available" and plan.kind in ("prototype", "mvp"):
                warnings.append(
                    f"{plan.label} depends on '{ds.name}', which is {ds.availability}. "
                    "Treat the lead time on that dependency as a schedule risk."
                )

    if not product.metrics:
        warnings.append(
            "No success metrics defined — the map cannot show whether the goal was achieved."
        )
    if not product.personas:
        warnings.append("No personas defined — scope is not traceable to a user.")
    if not any(r.burn_down_by for r in product.risks) and product.risks:
        warnings.append(
            "No risk has a burn_down_by version — risks are listed but never scheduled "
            "to be retired."
        )
    unscored = [c.name for c in product.capabilities if c.confidence >= 0.95 and c.effort > 8]
    if unscored:
        warnings.append(
            "Large items estimated at near-certain confidence: "
            + ", ".join(unscored)
            + ". Confidence that high on work that big is usually optimism, not information."
        )
    return warnings
