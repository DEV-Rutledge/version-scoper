"""Capability scoring.

Two industry-standard models are computed and blended so that neither one's
blind spot decides the roadmap on its own:

* **RICE** — ``(reach x impact x confidence) / effort``. Good at "how much user
  value per person-week", blind to urgency.
* **WSJF** — ``cost of delay / job size`` where cost of delay is
  ``value + time criticality + risk reduction``. Good at sequencing, blind to
  how many users are actually touched.

Both are normalized to 0-100 across the portfolio and blended. Normalizing is
what makes the numbers comparable; the raw values are kept for auditability.
"""

from __future__ import annotations

from .models import Capability, ScoreCard

RICE_WEIGHT = 0.5
WSJF_WEIGHT = 0.5


def rice(cap: Capability) -> float:
    """Reach (as a fraction of users) x impact x confidence, per person-week."""
    reach = max(cap.reach, 0.0) / 100.0
    return (reach * cap.value * cap.confidence) / max(cap.effort, 0.1)


def wsjf(cap: Capability) -> float:
    """Cost of delay divided by job size."""
    cost_of_delay = cap.value + cap.time_criticality + cap.risk_reduction
    return cost_of_delay / max(cap.effort, 0.1)


def _normalize(values: dict[str, float]) -> dict[str, float]:
    """Scale to 0-100. A flat portfolio normalizes to 100 rather than 0 so that
    an undifferentiated backlog does not silently read as worthless."""
    if not values:
        return {}
    lo, hi = min(values.values()), max(values.values())
    if hi - lo < 1e-9:
        return {k: 100.0 for k in values}
    return {k: 100.0 * (v - lo) / (hi - lo) for k, v in values.items()}


def score_all(capabilities: list[Capability]) -> dict[str, ScoreCard]:
    """Score a portfolio, returning cards keyed by capability id and ranked."""
    raw_rice = {c.id: rice(c) for c in capabilities}
    raw_wsjf = {c.id: wsjf(c) for c in capabilities}
    n_rice = _normalize(raw_rice)
    n_wsjf = _normalize(raw_wsjf)

    cards = {
        c.id: ScoreCard(
            capability_id=c.id,
            rice=raw_rice[c.id],
            wsjf=raw_wsjf[c.id],
            composite=RICE_WEIGHT * n_rice[c.id] + WSJF_WEIGHT * n_wsjf[c.id],
        )
        for c in capabilities
    }

    for rank, cap_id in enumerate(
        sorted(cards, key=lambda cid: (-cards[cid].composite, cid)), start=1
    ):
        cards[cap_id].rank = rank
    return cards
