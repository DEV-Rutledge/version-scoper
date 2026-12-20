"""Interactive intake: builds a product spec by interviewing the user.

The question order mirrors how a product engineer actually scopes: goal first,
then who it is for and how success is measured, then constraints, then the
scope itself. Capabilities are scored as they are entered, because estimating
in the same breath as describing is what makes the numbers honest.
"""

from __future__ import annotations

import sys
from datetime import date, datetime

from .models import (
    Capability,
    Constraints,
    DataSource,
    Metric,
    NFR,
    Persona,
    Product,
    Risk,
    TeamRole,
    slugify,
)

BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[36m"
RESET = "\033[0m"


class InterviewAborted(Exception):
    """Raised when the user cancels the interview."""


def _color(text: str, code: str) -> str:
    return f"{code}{text}{RESET}" if sys.stdout.isatty() else text


def banner(text: str, subtitle: str = "") -> None:
    print()
    print(_color(f"── {text} " + "─" * max(4, 58 - len(text)), CYAN))
    if subtitle:
        print(_color(f"   {subtitle}", DIM))


def ask(prompt: str, default: str = "", required: bool = False, hint: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    if hint:
        print(_color(f"   {hint}", DIM))
    while True:
        try:
            raw = input(_color(f"{prompt}{suffix}: ", BOLD)).strip()
        except (EOFError, KeyboardInterrupt) as exc:
            raise InterviewAborted("interview cancelled") from exc
        value = raw or default
        if value or not required:
            return value
        print("   This one is required.")


def ask_multiline(prompt: str, hint: str = "") -> list[str]:
    print(_color(f"{prompt}", BOLD))
    if hint:
        print(_color(f"   {hint}", DIM))
    print(_color("   One per line; blank line to finish.", DIM))
    out = []
    while True:
        try:
            line = input("   - ").strip()
        except (EOFError, KeyboardInterrupt) as exc:
            raise InterviewAborted("interview cancelled") from exc
        if not line:
            return out
        out.append(line)


def ask_list(prompt: str, default: str = "", hint: str = "") -> list[str]:
    raw = ask(prompt, default, hint=hint or "Comma-separated.")
    return [v.strip() for v in raw.split(",") if v.strip()]


def ask_float(prompt: str, default: float, lo: float, hi: float) -> float:
    while True:
        raw = ask(prompt, str(default))
        try:
            value = float(raw)
        except ValueError:
            print(f"   Enter a number between {lo} and {hi}.")
            continue
        if lo <= value <= hi:
            return value
        print(f"   Must be between {lo} and {hi}.")


def ask_choice(prompt: str, options: list[str], default: str) -> str:
    while True:
        value = ask(f"{prompt} ({'/'.join(options)})", default).lower()
        if value in options:
            return value
        print(f"   Choose one of: {', '.join(options)}")


def ask_bool(prompt: str, default: bool = False) -> bool:
    value = ask(f"{prompt} (y/n)", "y" if default else "n").lower()
    return value.startswith("y")


def ask_date(prompt: str, default: date | None = None) -> date | None:
    fallback = (default or date.today()).isoformat()
    while True:
        raw = ask(prompt, fallback, hint="YYYY-MM-DD, or 'none'")
        if raw.lower() in ("none", "-", "tbd"):
            return None
        try:
            return datetime.strptime(raw, "%Y-%m-%d").date()
        except ValueError:
            print("   Use YYYY-MM-DD.")


def _another(noun: str, count: int) -> bool:
    label = f"Add {'another' if count else 'a'} {noun}?"
    return ask_bool(label, default=count == 0)


def _unique_id(seed: str, taken: set[str]) -> str:
    base = slugify(seed) or "item"
    ident, n = base, 2
    while ident in taken:
        ident, n = f"{base}-{n}", n + 1
    taken.add(ident)
    return ident


# --- sections ---------------------------------------------------------------


def _product_basics() -> Product:
    banner("1. Product", "What is being built, and what has to be true for it to have worked.")
    name = ask("Product name", required=True)
    tagline = ask("One-line description")
    problem = ask("Problem being solved", hint="Whose pain, and what it costs them today.")
    goal = ask(
        "Goal this versioning map must achieve",
        required=True,
        hint="Outcome, not output. The whole map is scoped backwards from this.",
    )
    vision = ask("Longer-term vision (optional)")
    market = ask("Target market / segment (optional)")
    stakeholders = ask_list("Stakeholders (optional)")
    return Product(
        name=name, tagline=tagline, problem=problem, goal=goal,
        vision=vision, target_market=market, stakeholders=stakeholders,
    )


def _personas() -> list[Persona]:
    banner("2. Users", "Scope that cannot be traced to a user is scope nobody asked for.")
    out: list[Persona] = []
    taken: set[str] = set()
    while _another("persona", len(out)):
        name = ask("  Persona name", required=True)
        out.append(Persona(
            id=_unique_id(name, taken),
            name=name,
            description=ask("  What is their context?"),
            jobs=ask_multiline("  Jobs to be done"),
            priority=ask_choice("  Priority", ["primary", "secondary"], "primary"),
        ))
    return out


def _metrics() -> list[Metric]:
    banner("3. Success metrics", "How you will know the goal was reached, and when.")
    out: list[Metric] = []
    while _another("success metric", len(out)):
        name = ask("  Metric", required=True)
        out.append(Metric(
            name=name,
            baseline=ask("  Baseline today", "unknown"),
            target=ask("  Target"),
            due=ask("  Version it should be proven by", "v1.0"),
            instrumentation=ask("  How it will be measured"),
        ))
    return out


def _constraints() -> Constraints:
    banner("4. Constraints", "Capacity is what turns a wish list into a version map.")
    start = ask_date("Planning start date")
    cadence = int(ask_float("Release cadence in weeks", 6, 1, 104))
    team: list[TeamRole] = []
    print(_color("   Team composition:", DIM))
    while _another("team role", len(team)):
        role = ask("  Role", "Senior Engineer")
        team.append(TeamRole(
            role=role,
            count=ask_float("  How many", 1, 0.1, 500),
            allocation=ask_float("  Fraction of their time on this product", 1.0, 0.05, 1.0),
        ))
    focus = ask_float(
        "Focus factor (delivery time / calendar time)", 0.7, 0.1, 1.0
    )
    horizon = int(ask_float("How many releases should the map cover", 4, 1, 12))
    return Constraints(
        start_date=start,
        release_cadence_weeks=cadence,
        focus_factor=focus,
        team=team or [TeamRole("Engineer", 3, 1.0)],
        horizon_versions=horizon,
        budget=ask("Budget note (optional)"),
        tech_stack=ask_list("Tech stack / platform constraints (optional)"),
        compliance=ask_list("Compliance or regulatory obligations (optional)"),
        hard_deadlines=ask_list("Immovable external dates (optional)"),
    )


def _data_sources() -> list[DataSource]:
    banner(
        "5. Connected data",
        "Feeds, APIs and systems the product reads from or writes to.",
    )
    out: list[DataSource] = []
    taken: set[str] = set()
    while _another("data source or integration", len(out)):
        name = ask("  Name", required=True)
        out.append(DataSource(
            id=_unique_id(name, taken),
            name=name,
            kind=ask_choice(
                "  Kind", ["api", "event-stream", "database", "file", "saas", "manual"], "api"
            ),
            direction=ask_choice(
                "  Direction", ["inbound", "outbound", "bidirectional"], "inbound"
            ),
            entities=ask_list("  Key entities it carries"),
            owner=ask("  Owning team or vendor"),
            criticality=ask_choice("  Criticality", ["low", "medium", "high"], "medium"),
            availability=ask_choice(
                "  Availability today",
                ["available", "needs-contract", "needs-build", "unknown"],
                "available",
            ),
            notes=ask("  Notes (optional)"),
        ))
    return out


def _nfrs() -> list[NFR]:
    banner("6. Quality gates", "Non-functional requirements, treated as release gates.")
    out: list[NFR] = []
    taken: set[str] = set()
    while _another("quality gate", len(out)):
        name = ask("  Gate name", required=True)
        out.append(NFR(
            id=_unique_id(name, taken),
            name=name,
            category=ask_choice(
                "  Category",
                ["performance", "security", "availability", "compliance",
                 "accessibility", "observability", "cost"],
                "performance",
            ),
            requirement=ask("  Measurable requirement", hint="e.g. p95 under 400 ms at 2k rps"),
            due=ask("  Version it must hold from", "v1.0"),
            verification=ask("  How it is verified"),
        ))
    return out


def _capabilities(personas, data, nfrs, labels: list[str]) -> list[Capability]:
    banner(
        "7. Capabilities",
        "The scope itself. Estimate as you go — effort is in person-weeks of delivery.",
    )
    persona_ids = [p.id for p in personas]
    data_ids = [d.id for d in data]
    nfr_ids = [n.id for n in nfrs]
    out: list[Capability] = []
    taken: set[str] = set()

    while _another("capability", len(out)):
        name = ask("  Capability name", required=True)
        cap = Capability(id=_unique_id(name, taken), name=name)
        cap.description = ask("  What it does")
        cap.category = ask("  Category", "Core")
        cap.moscow = ask_choice(
            "  MoSCoW tier against the goal", ["must", "should", "could", "wont"], "should"
        )
        cap.effort = ask_float("  Effort in person-weeks", 4, 0.1, 1000)
        cap.value = ask_float("  Value to the goal (1-10)", 5, 1, 10)
        cap.reach = ask_float("  % of target users it touches", 50, 0, 100)
        cap.confidence = ask_float("  Confidence in these estimates (0-1)", 0.7, 0.05, 1)
        if ask_bool("  Set advanced scoring inputs?", False):
            cap.time_criticality = ask_float("  Time criticality (1-10)", 5, 1, 10)
            cap.risk_reduction = ask_float("  Risk retired / opportunity opened (1-10)", 3, 1, 10)
        cap.risk = int(ask_float("  Delivery risk (1-5)", 2, 1, 5))
        cap.spike = cap.risk >= 4 or ask_bool("  Is this a spike / experiment?", False)
        if persona_ids:
            cap.personas = _pick("  Personas served", persona_ids, personas)
        if data_ids:
            cap.data = _pick("  Data sources it needs", data_ids, data)
        if nfr_ids:
            cap.nfr = _pick("  Quality gates it must meet", nfr_ids, nfrs)
        cap.acceptance = ask_multiline("  Acceptance criteria")
        if labels:
            pin = ask(f"  Pin to a specific release ({'/'.join(labels)}), or blank")
            cap.pin = pin if pin in labels else ""
        out.append(cap)

    # Dependencies are asked in a second pass so every id already exists.
    if len(out) > 1:
        banner("7b. Dependencies", "What must exist before each capability can ship.")
        for cap in out:
            others = [c for c in out if c.id != cap.id]
            listing = ", ".join(c.id for c in others)
            print(_color(f"   available: {listing}", DIM))
            picked = ask_list(f"  {cap.name} depends on", "")
            cap.depends_on = [pid for pid in picked if any(c.id == pid for c in others)]
    return out


def _pick(prompt: str, ids: list[str], items) -> list[str]:
    print(_color(f"   available: {', '.join(f'{i.id} ({i.name})' for i in items)}", DIM))
    picked = ask_list(prompt, "")
    return [p for p in picked if p in ids]


def _risks(labels: list[str]) -> list[Risk]:
    banner("8. Risks", "What could make this map wrong, and when you will find out.")
    out: list[Risk] = []
    while _another("risk", len(out)):
        desc = ask("  Risk", required=True)
        out.append(Risk(
            id=f"r{len(out) + 1}",
            description=desc,
            likelihood=int(ask_float("  Likelihood (1-5)", 3, 1, 5)),
            impact=int(ask_float("  Impact (1-5)", 3, 1, 5)),
            mitigation=ask("  Mitigation"),
            owner=ask("  Owner"),
            burn_down_by=ask(
                "  Retired by which release", labels[0] if labels else "v1.0"
            ),
        ))
    return out


def _closing(product: Product) -> None:
    banner("9. Context", "Everything a reader needs to challenge the plan fairly.")
    product.assumptions = ask_multiline(
        "Assumptions this plan depends on",
        "Things you believe but have not proven.",
    )
    product.open_questions = ask_multiline("Open questions")
    product.out_of_scope = ask_multiline(
        "Explicit non-goals", "Stating these is what stops scope creep later."
    )


def run() -> Product:
    """Run the full interview and return a populated (unvalidated) Product."""
    if not sys.stdin.isatty():
        raise InterviewAborted(
            "the interview needs an interactive terminal — "
            "use `version-scoper build <spec.yaml>` for non-interactive runs"
        )
    print(_color("\nversion-scoper — product versioning map", BOLD))
    print(_color("Answer what you know; press Enter to accept a default and move on.", DIM))
    print(_color("Every answer lands in a reusable spec file you can edit and re-run.\n", DIM))

    product = _product_basics()
    product.personas = _personas()
    product.metrics = _metrics()
    product.constraints = _constraints()
    product.data = _data_sources()
    product.nfrs = _nfrs()
    product.capabilities = _capabilities(
        product.personas, product.data, product.nfrs, labels=[]
    )
    product.risks = _risks([])
    _closing(product)
    return product
