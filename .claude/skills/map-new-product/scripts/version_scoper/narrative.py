"""Derived prose and tabular data shared by the Markdown and PDF renderers.

Both documents must say the same thing. Anything computed rather than copied
from the spec lives here so the two renderers cannot drift apart.
"""

from __future__ import annotations

from datetime import date

from .models import MOSCOW_LABEL, MOSCOW_NOUN, MOSCOW_ORDER, Capability, ReleasePlan, Roadmap

TOOL_NAME = "version-scoper"


def fmt_date(value: date | None) -> str:
    return value.strftime("%d %b %Y") if value else "TBD"


def fmt_window(plan: ReleasePlan) -> str:
    if plan.start_date and plan.end_date:
        return f"{fmt_date(plan.start_date)} – {fmt_date(plan.end_date)}"
    return f"{plan.weeks} week window"


def fmt_pw(value: float) -> str:
    return f"{value:g} pw"


def fmt_caps(count: int) -> str:
    return f"{count} cap" if count == 1 else f"{count} caps"


def portfolio_stats(roadmap: Roadmap) -> dict:
    caps = roadmap.product.capabilities
    scheduled = {cid for r in roadmap.releases for cid in r.capability_ids}
    total_effort = sum(c.effort for c in caps)
    scheduled_effort = sum(c.effort for c in caps if c.id in scheduled)
    return {
        "capabilities": len(caps),
        "scheduled": len(scheduled),
        "deferred": len(roadmap.beyond_horizon),
        "excluded": len(roadmap.excluded),
        "releases": len(roadmap.releases),
        "total_effort": total_effort,
        "scheduled_effort": scheduled_effort,
        "coverage": (100.0 * scheduled_effort / total_effort) if total_effort else 0.0,
        "capacity": sum(r.capacity for r in roadmap.releases),
        "fte": roadmap.product.constraints.fte,
        "horizon_weeks": sum(r.weeks for r in roadmap.releases),
    }


def executive_summary(roadmap: Roadmap) -> list[str]:
    """Three paragraphs a stakeholder can read without opening the rest."""
    p = roadmap.product
    s = portfolio_stats(roadmap)
    mvp = next((r for r in roadmap.releases if r.kind == "mvp"), None)
    first = roadmap.releases[0] if roadmap.releases else None
    paras: list[str] = []

    goal_line = (
        f"**{p.name}** exists to {_lower_first(p.goal.rstrip('.'))}. "
        f"This map sequences {s['capabilities']} candidate capabilities "
        f"({s['total_effort']:g} person-weeks of estimated work) across "
        f"{s['releases']} releases spanning {s['horizon_weeks']} weeks, "
        f"delivered by {s['fte']:g} FTE at a {p.constraints.focus_factor:.0%} focus factor "
        f"({s['capacity']:g} person-weeks of usable capacity)."
    )
    paras.append(goal_line)

    if mvp:
        mvp_caps = len(mvp.capability_ids)
        paras.append(
            f"The commitment that matters is **{mvp.label} — {mvp.name}**, "
            f"scheduled for {fmt_window(mvp)}. It carries {mvp_caps} "
            f"{'capability' if mvp_caps == 1 else 'capabilities'} "
            f"({fmt_pw(mvp.committed)} against {fmt_pw(mvp.capacity)} of capacity, "
            f"{mvp.utilization:.0f}% utilization) and is the first release at which the "
            f"product goal is verifiable end to end. "
            + (
                f"{first.label} ahead of it is a timeboxed {first.weeks}-week risk burndown, "
                "not a delivery release — its output is decisions, not features."
                if first and first is not mvp and first.kind == "prototype"
                else ""
            )
        )
    elif first:
        paras.append(
            f"The first release is **{first.label} — {first.name}** ({fmt_window(first)}), "
            f"carrying {len(first.capability_ids)} capabilities at {first.utilization:.0f}% "
            "of available capacity."
        )

    cut = []
    if roadmap.beyond_horizon:
        cut.append(
            f"{len(roadmap.beyond_horizon)} "
            f"{'capability falls' if len(roadmap.beyond_horizon) == 1 else 'capabilities fall'} "
            "outside the horizon"
        )
    if roadmap.excluded:
        n = len(roadmap.excluded)
        cut.append(f"{n} {'is' if n == 1 else 'are'} explicitly out of scope")
    tail = "; ".join(cut) if cut else "every candidate capability is scheduled inside the horizon"
    paras.append(
        f"Coverage is {s['coverage']:.0f}% of estimated effort — {tail}. "
        f"Section 10 records the cut line and the reason each item sits below it. "
        + (
            f"{len(roadmap.warnings)} planning "
            f"{'advisory is' if len(roadmap.warnings) == 1 else 'advisories are'} "
            "raised in Section 13 and should be resolved before this map is treated as "
            "a commitment."
            if roadmap.warnings
            else "No planning advisories were raised."
        )
    )
    return paras


def release_rationale(roadmap: Roadmap, plan: ReleasePlan) -> str:
    """Why this release contains what it contains — and what it just missed."""
    by_id = {c.id: c for c in roadmap.product.capabilities}
    caps = [by_id[cid] for cid in plan.capability_ids]
    if not caps:
        return (
            "No capabilities were allocated to this release. Either the ladder has more "
            "releases than the portfolio needs, or upstream releases absorbed the available scope."
        )
    tiers = {}
    for cap in caps:
        tiers[cap.moscow] = tiers.get(cap.moscow, 0) + 1
    tier_text = ", ".join(
        f"{count} {MOSCOW_NOUN[tier][0 if count == 1 else 1]}"
        for tier, count in sorted(tiers.items(), key=lambda kv: MOSCOW_ORDER[kv[0]])
    )
    text = (
        f"Scope is {tier_text}, totalling {fmt_pw(plan.committed)} against "
        f"{fmt_pw(plan.capacity)} of capacity ({plan.utilization:.0f}% utilization). "
    )
    cut = [d for d in plan.deferrals if d.reason.startswith("below the capacity cut line")]
    if cut:
        first = by_id[cut[0].capability_id]
        text += (
            f"The first item below the cut line is **{first.name}** "
            f"({fmt_pw(first.effort)}, rank #{roadmap.scores[first.id].rank} of "
            f"{len(roadmap.product.capabilities)}); it is the cheapest thing to pull forward "
            "if capacity is added."
        )
    else:
        text += "Nothing was cut from this release for capacity reasons."
    return text


def capability_row(roadmap: Roadmap, cap: Capability, assigned: str) -> list[str]:
    card = roadmap.scores[cap.id]
    return [
        cap.id,
        cap.name,
        MOSCOW_LABEL[cap.moscow].replace(" (this horizon)", ""),
        f"{cap.value:g}",
        f"{cap.reach:g}%",
        f"{cap.confidence:.0%}",
        f"{cap.effort:g}",
        f"{card.composite:.0f}",
        f"#{card.rank}",
        assigned,
    ]


CAPABILITY_HEADERS = [
    "ID", "Capability", "Tier", "Value", "Reach", "Conf.", "Effort (pw)",
    "Score", "Rank", "Release",
]


def assignment_map(roadmap: Roadmap) -> dict[str, str]:
    out = {}
    for plan in roadmap.releases:
        for cid in plan.capability_ids:
            out[cid] = plan.label
    for d in roadmap.beyond_horizon:
        out[d.capability_id] = "Backlog"
    for d in roadmap.excluded:
        out[d.capability_id] = "Out of scope"
    return out


METHODOLOGY = [
    (
        "Scoring",
        "Every capability is scored twice. RICE — (reach x value x confidence) / effort — "
        "measures user value bought per person-week. WSJF — (value + time criticality + "
        "risk reduction) / effort — measures the cost of delaying it. Both are normalized "
        "to 0-100 across the portfolio and averaged into the composite score. Two models "
        "are used because each has a blind spot: RICE ignores urgency, WSJF ignores how "
        "many users are actually touched.",
    ),
    (
        "Sequencing",
        "Allocation walks the release ladder in order, and inside each release considers "
        "capabilities by MoSCoW tier first, then dependency depth, then composite score. "
        "Tier leads so that a committed must-have is never displaced by a nice-to-have that "
        "happens to sit nearer the root of the dependency graph; depth then orders work "
        "inside a tier, so a prerequisite and the thing that needs it can land together. "
        "Sequencing is enforced separately: a capability is only eligible once everything it "
        "depends on is committed to the same release or an earlier one. Scope is then "
        "greedily fitted against the release's capacity budget.",
    ),
    (
        "Capacity",
        "Capacity per release = FTE x release weeks x focus factor. The focus factor is the "
        "fraction of calendar time that survives meetings, support, interrupts and leave. "
        "Person-week estimates are treated as delivery effort, not calendar duration.",
    ),
    (
        "Release archetypes",
        "A prototype release only admits the risk-burndown closure: capabilities flagged as "
        "spikes or scored at delivery risk 4+, plus everything they depend on. An MVP only "
        "admits must-have work. Later releases admit the remainder in score order. This is "
        "what stops an MVP from quietly accumulating nice-to-haves.",
    ),
    (
        "Limits",
        "This is a scoping model, not a schedule. It assumes estimates are independent, that "
        "capacity is fungible across roles, and that a release's scope is fixed at its start. "
        "It does not model individual assignment, holidays, hiring ramp, or partial delivery. "
        "Treat the release windows as sizing, and re-run the map when estimates change.",
    ),
]


def _lower_first(text: str) -> str:
    if not text:
        return text
    if len(text) > 1 and text[1].isupper():  # acronym like "API-first ..."
        return text
    return text[0].lower() + text[1:]
