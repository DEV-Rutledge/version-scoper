"""Machine-readable export of a planned roadmap.

The JSON artifact is a first-class output, not a debug dump: it is what lets the
map feed a ticket tracker, a dashboard, or a diff between two planning runs.
"""

from __future__ import annotations

import json

from .models import Roadmap
from .narrative import assignment_map, executive_summary, portfolio_stats


def roadmap_to_dict(roadmap: Roadmap) -> dict:
    p = roadmap.product
    assigned = assignment_map(roadmap)
    by_id = {c.id: c for c in p.capabilities}
    return {
        "tool": "version-scoper",
        "tool_version": roadmap.tool_version,
        "generated_at": roadmap.generated_at,
        "product": {
            "name": p.name,
            "slug": p.slug,
            "tagline": p.tagline,
            "goal": p.goal,
            "problem": p.problem,
        },
        "summary": {
            **{k: (round(v, 2) if isinstance(v, float) else v)
               for k, v in portfolio_stats(roadmap).items()},
            "narrative": executive_summary(roadmap),
        },
        "releases": [
            {
                "label": r.label,
                "name": r.name,
                "kind": r.kind,
                "status": r.status,
                "weeks": r.weeks,
                "start_date": r.start_date.isoformat() if r.start_date else None,
                "end_date": r.end_date.isoformat() if r.end_date else None,
                "goal": r.goal,
                "capacity_person_weeks": r.capacity,
                "committed_person_weeks": r.committed,
                "utilization_pct": r.utilization,
                "capabilities": [
                    {
                        "id": cid,
                        "name": by_id[cid].name,
                        "moscow": by_id[cid].moscow,
                        "effort_person_weeks": by_id[cid].effort,
                        "score": round(roadmap.scores[cid].composite, 1),
                        "rank": roadmap.scores[cid].rank,
                        "depends_on": by_id[cid].depends_on,
                        "data": by_id[cid].data,
                        "acceptance": by_id[cid].acceptance,
                    }
                    for cid in r.capability_ids
                ],
                "exit_criteria": r.exit_criteria,
                "nfr_gates": r.nfr_gates,
                "metrics": r.metrics,
                "risks_retired": r.risks_burned,
                "data_first_needed": r.data_first_needed,
                "deferred": [
                    {"id": d.capability_id, "name": by_id[d.capability_id].name,
                     "reason": d.reason}
                    for d in r.deferrals
                ],
            }
            for r in roadmap.releases
        ],
        "scores": [roadmap.scores[c.id].as_dict() for c in p.capabilities],
        "assignments": assigned,
        "beyond_horizon": [
            {"id": d.capability_id, "name": by_id[d.capability_id].name, "reason": d.reason}
            for d in roadmap.beyond_horizon
        ],
        "excluded": [
            {"id": d.capability_id, "name": by_id[d.capability_id].name, "reason": d.reason}
            for d in roadmap.excluded
        ],
        "warnings": roadmap.warnings,
    }


def to_json(roadmap: Roadmap) -> str:
    return json.dumps(roadmap_to_dict(roadmap), indent=2, ensure_ascii=False) + "\n"
