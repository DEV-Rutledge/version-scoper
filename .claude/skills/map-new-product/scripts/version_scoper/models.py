"""Domain model for a product versioning map.

Everything the tool reasons about is expressed here as plain dataclasses so the
spec file, the planning engine and the renderers all agree on one vocabulary.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from typing import Any

SCHEMA_VERSION = 1

MOSCOW_ORDER = {"must": 0, "should": 1, "could": 2, "wont": 3}
MOSCOW_LABEL = {
    "must": "Must",
    "should": "Should",
    "could": "Could",
    "wont": "Won't (this horizon)",
}

# Reads correctly in a sentence, unlike the table label: "3 must-haves, 1 should-have".
MOSCOW_NOUN = {
    "must": ("must-have", "must-haves"),
    "should": ("should-have", "should-haves"),
    "could": ("could-have", "could-haves"),
    "wont": ("won't-have", "won't-haves"),
}

# Release archetypes. Each one answers a different question, which is why the
# planner treats them differently when deciding what is allowed in.
VERSION_KINDS = {
    "prototype": "Burn down the riskiest unknowns before committing to a build.",
    "mvp": "Smallest coherent release that delivers the product goal end to end.",
    "iterate": "Harden and round out the MVP against real usage.",
    "expand": "Extend the product into adjacent jobs and segments.",
    "scale": "Scale, efficiency and operational maturity.",
}

DEFAULT_LADDER = [
    ("v0.1", "Risk Burndown", "prototype"),
    ("v1.0", "Minimum Viable Product", "mvp"),
    ("v1.1", "Hardening & Adoption", "iterate"),
    ("v2.0", "Expansion", "expand"),
    ("v3.0", "Scale & Efficiency", "scale"),
]


def slugify(value: str) -> str:
    """Filesystem-safe, lowercase, hyphenated identifier."""
    value = unicodedata.normalize("NFKD", str(value))
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^\w\s-]", "", value).strip().lower()
    value = re.sub(r"[\s_-]+", "-", value)
    return value or "product"


@dataclass
class Persona:
    id: str
    name: str
    description: str = ""
    jobs: list[str] = field(default_factory=list)
    priority: str = "primary"  # primary | secondary


@dataclass
class Metric:
    name: str
    baseline: str = "unknown"
    target: str = ""
    due: str = ""  # version label this metric is expected to move
    instrumentation: str = ""


@dataclass
class DataSource:
    """An input/output the product is connected to: feed, API, warehouse, SaaS."""

    id: str
    name: str
    kind: str = "api"  # api | event-stream | database | file | saas | manual
    direction: str = "inbound"  # inbound | outbound | bidirectional
    entities: list[str] = field(default_factory=list)
    owner: str = ""
    criticality: str = "medium"  # low | medium | high
    availability: str = "available"  # available | needs-contract | needs-build | unknown
    notes: str = ""


@dataclass
class NFR:
    """Non-functional requirement, treated as a release gate rather than scope."""

    id: str
    name: str
    category: str = "performance"
    requirement: str = ""
    due: str = ""  # version label the gate must hold from
    verification: str = ""


@dataclass
class Risk:
    id: str
    description: str
    likelihood: int = 3  # 1-5
    impact: int = 3  # 1-5
    mitigation: str = ""
    owner: str = ""
    burn_down_by: str = ""  # version label

    @property
    def exposure(self) -> int:
        return int(self.likelihood) * int(self.impact)

    @property
    def severity(self) -> str:
        e = self.exposure
        if e >= 15:
            return "Critical"
        if e >= 9:
            return "High"
        if e >= 4:
            return "Medium"
        return "Low"


@dataclass
class Capability:
    """A unit of product scope. The atom the versioning map allocates."""

    id: str
    name: str
    description: str = ""
    category: str = "Core"
    personas: list[str] = field(default_factory=list)
    moscow: str = "should"
    value: float = 5.0  # 1-10 business + user value
    reach: float = 50.0  # % of target users touched
    confidence: float = 0.7  # 0-1 confidence in value/effort estimates
    effort: float = 4.0  # person-weeks
    time_criticality: float = 5.0  # 1-10 decay of value if delayed
    risk_reduction: float = 3.0  # 1-10 opportunity enablement / risk retired
    risk: int = 2  # 1-5 delivery/technical risk
    spike: bool = False  # true => belongs in a prototype release
    depends_on: list[str] = field(default_factory=list)
    data: list[str] = field(default_factory=list)
    nfr: list[str] = field(default_factory=list)
    acceptance: list[str] = field(default_factory=list)
    pin: str = ""  # force into a specific version label
    notes: str = ""

    @property
    def moscow_rank(self) -> int:
        return MOSCOW_ORDER.get(self.moscow, 1)


@dataclass
class TeamRole:
    role: str
    count: float = 1.0
    allocation: float = 1.0  # fraction of time on this product

    @property
    def fte(self) -> float:
        return float(self.count) * float(self.allocation)


@dataclass
class Constraints:
    start_date: date | None = None
    release_cadence_weeks: int = 6
    focus_factor: float = 0.7  # fraction of calendar time that becomes delivery
    team: list[TeamRole] = field(default_factory=list)
    horizon_versions: int = 4
    budget: str = ""
    tech_stack: list[str] = field(default_factory=list)
    compliance: list[str] = field(default_factory=list)
    hard_deadlines: list[str] = field(default_factory=list)

    @property
    def fte(self) -> float:
        return sum(r.fte for r in self.team)

    def capacity_person_weeks(self, weeks: int | None = None) -> float:
        """Delivery capacity, in person-weeks, for one release window."""
        weeks = weeks if weeks is not None else self.release_cadence_weeks
        return round(self.fte * weeks * self.focus_factor, 2)


# Tracking state for a release. Lives in the spec, not in the document, so that
# regenerating the map preserves where delivery has actually got to.
VERSION_STATUS = {
    "planned": "Planned",
    "in-progress": "In progress",
    "shipped": "Shipped",
    "cancelled": "Cancelled",
}


@dataclass
class VersionSpec:
    """Author-declared release slot (optional; a default ladder is used if absent)."""

    label: str
    name: str = ""
    kind: str = "iterate"
    weeks: int | None = None
    goal: str = ""
    status: str = "planned"


@dataclass
class Product:
    name: str
    tagline: str = ""
    problem: str = ""
    goal: str = ""
    vision: str = ""
    target_market: str = ""
    stakeholders: list[str] = field(default_factory=list)
    personas: list[Persona] = field(default_factory=list)
    metrics: list[Metric] = field(default_factory=list)
    constraints: Constraints = field(default_factory=Constraints)
    versions: list[VersionSpec] = field(default_factory=list)
    data: list[DataSource] = field(default_factory=list)
    capabilities: list[Capability] = field(default_factory=list)
    nfrs: list[NFR] = field(default_factory=list)
    risks: list[Risk] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    open_questions: list[str] = field(default_factory=list)
    out_of_scope: list[str] = field(default_factory=list)

    @property
    def slug(self) -> str:
        return slugify(self.name)

    def capability(self, cap_id: str) -> Capability | None:
        return next((c for c in self.capabilities if c.id == cap_id), None)

    def data_source(self, ds_id: str) -> DataSource | None:
        return next((d for d in self.data if d.id == ds_id), None)

    def nfr(self, nfr_id: str) -> NFR | None:
        return next((n for n in self.nfrs if n.id == nfr_id), None)

    def persona(self, pid: str) -> Persona | None:
        return next((p for p in self.personas if p.id == pid), None)


# --- planning outputs -------------------------------------------------------


@dataclass
class ScoreCard:
    capability_id: str
    rice: float
    wsjf: float
    composite: float  # 0-100 normalized blend
    rank: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "capability_id": self.capability_id,
            "rice": round(self.rice, 2),
            "wsjf": round(self.wsjf, 2),
            "composite": round(self.composite, 1),
            "rank": self.rank,
        }


@dataclass
class Deferral:
    capability_id: str
    reason: str


@dataclass
class ReleasePlan:
    label: str
    name: str
    kind: str
    weeks: int
    capacity: float
    status: str = "planned"
    capability_ids: list[str] = field(default_factory=list)
    start_date: date | None = None
    end_date: date | None = None
    goal: str = ""
    exit_criteria: list[str] = field(default_factory=list)
    metrics: list[str] = field(default_factory=list)
    nfr_gates: list[str] = field(default_factory=list)
    risks_burned: list[str] = field(default_factory=list)
    data_first_needed: list[str] = field(default_factory=list)
    deferrals: list[Deferral] = field(default_factory=list)

    @property
    def committed(self) -> float:
        return round(self._committed, 2)

    _committed: float = 0.0

    @property
    def utilization(self) -> float:
        if self.capacity <= 0:
            return 0.0
        return round(100.0 * self._committed / self.capacity, 1)

    @property
    def cutline(self) -> list[Deferral]:
        """Deferrals worth showing a reader: what genuinely just missed the release.

        Items rejected because the release archetype does not admit their tier
        are omitted — that is a rule, not a decision about this release.
        """
        return [
            d for d in self.deferrals
            if d.reason.startswith(("below the capacity cut line", "blocked by dependency"))
        ]


@dataclass
class Roadmap:
    product: Product
    releases: list[ReleasePlan]
    scores: dict[str, ScoreCard]
    beyond_horizon: list[Deferral] = field(default_factory=list)
    excluded: list[Deferral] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    generated_at: str = ""
    tool_version: str = ""

    def release(self, label: str) -> ReleasePlan | None:
        return next((r for r in self.releases if r.label == label), None)
