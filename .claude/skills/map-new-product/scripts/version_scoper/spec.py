"""Load, validate and serialize product specs (YAML or JSON)."""

from __future__ import annotations

import json
from dataclasses import asdict, fields, is_dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .models import (
    MOSCOW_ORDER,
    SCHEMA_VERSION,
    VERSION_STATUS,
    Capability,
    Constraints,
    DataSource,
    Metric,
    NFR,
    Persona,
    Product,
    Risk,
    TeamRole,
    VersionSpec,
    slugify,
)

try:  # PyYAML is the only runtime dependency for spec files
    import yaml
except ImportError:  # pragma: no cover - exercised only on bare installs
    yaml = None


class SpecError(ValueError):
    """Raised when a spec file cannot be parsed into a valid Product."""


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return [v for v in value if v is not None]
    return [value]


def _as_str_list(value: Any) -> list[str]:
    return [str(v).strip() for v in _as_list(value) if str(v).strip()]


def _as_date(value: Any, where: str) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime(str(value).strip(), "%Y-%m-%d").date()
    except ValueError as exc:
        raise SpecError(f"{where}: expected a YYYY-MM-DD date, got {value!r}") from exc


def _num(value: Any, default: float, where: str, lo: float, hi: float) -> float:
    if value in (None, ""):
        return default
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise SpecError(f"{where}: expected a number, got {value!r}") from exc
    if not lo <= num <= hi:
        raise SpecError(f"{where}: {num} is outside the allowed range {lo}-{hi}")
    return num


def _build(cls, raw: dict, known_keys: set[str], where: str):
    unknown = set(raw) - known_keys
    if unknown:
        raise SpecError(f"{where}: unknown field(s) {sorted(unknown)}")
    return cls


def _require_id(raw: dict, fallback_source: str, where: str, seen: set[str]) -> str:
    ident = str(raw.get("id") or slugify(raw.get(fallback_source, ""))).strip()
    if not ident:
        raise SpecError(f"{where}: an 'id' (or '{fallback_source}') is required")
    if ident in seen:
        raise SpecError(f"{where}: duplicate id {ident!r}")
    seen.add(ident)
    return ident


# --- section parsers --------------------------------------------------------


def _parse_personas(raw: Any) -> list[Persona]:
    out, seen = [], set()
    for i, item in enumerate(_as_list(raw)):
        where = f"personas[{i}]"
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping")
        _build(Persona, item, {"id", "name", "description", "jobs", "priority"}, where)
        name = str(item.get("name") or item.get("id") or "").strip()
        if not name:
            raise SpecError(f"{where}: 'name' is required")
        out.append(
            Persona(
                id=_require_id(item, "name", where, seen),
                name=name,
                description=str(item.get("description", "")).strip(),
                jobs=_as_str_list(item.get("jobs")),
                priority=str(item.get("priority", "primary")).strip().lower(),
            )
        )
    return out


def _parse_metrics(raw: Any) -> list[Metric]:
    out = []
    for i, item in enumerate(_as_list(raw)):
        where = f"metrics[{i}]"
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping")
        _build(Metric, item, {"name", "baseline", "target", "due", "instrumentation"}, where)
        if not str(item.get("name", "")).strip():
            raise SpecError(f"{where}: 'name' is required")
        out.append(
            Metric(
                name=str(item["name"]).strip(),
                baseline=str(item.get("baseline", "unknown")).strip(),
                target=str(item.get("target", "")).strip(),
                due=str(item.get("due", "")).strip(),
                instrumentation=str(item.get("instrumentation", "")).strip(),
            )
        )
    return out


def _parse_data(raw: Any) -> list[DataSource]:
    out, seen = [], set()
    for i, item in enumerate(_as_list(raw)):
        where = f"data[{i}]"
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping")
        _build(
            DataSource,
            item,
            {
                "id", "name", "kind", "direction", "entities",
                "owner", "criticality", "availability", "notes",
            },
            where,
        )
        name = str(item.get("name") or item.get("id") or "").strip()
        if not name:
            raise SpecError(f"{where}: 'name' is required")
        out.append(
            DataSource(
                id=_require_id(item, "name", where, seen),
                name=name,
                kind=str(item.get("kind", "api")).strip().lower(),
                direction=str(item.get("direction", "inbound")).strip().lower(),
                entities=_as_str_list(item.get("entities")),
                owner=str(item.get("owner", "")).strip(),
                criticality=str(item.get("criticality", "medium")).strip().lower(),
                availability=str(item.get("availability", "available")).strip().lower(),
                notes=str(item.get("notes", "")).strip(),
            )
        )
    return out


def _parse_nfrs(raw: Any) -> list[NFR]:
    out, seen = [], set()
    for i, item in enumerate(_as_list(raw)):
        where = f"nfrs[{i}]"
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping")
        _build(NFR, item, {"id", "name", "category", "requirement", "due", "verification"}, where)
        name = str(item.get("name") or item.get("id") or "").strip()
        if not name:
            raise SpecError(f"{where}: 'name' is required")
        out.append(
            NFR(
                id=_require_id(item, "name", where, seen),
                name=name,
                category=str(item.get("category", "performance")).strip().lower(),
                requirement=str(item.get("requirement", "")).strip(),
                due=str(item.get("due", "")).strip(),
                verification=str(item.get("verification", "")).strip(),
            )
        )
    return out


def _parse_risks(raw: Any) -> list[Risk]:
    out, seen = [], set()
    for i, item in enumerate(_as_list(raw)):
        where = f"risks[{i}]"
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping")
        _build(
            Risk,
            item,
            {"id", "description", "likelihood", "impact", "mitigation", "owner", "burn_down_by"},
            where,
        )
        desc = str(item.get("description", "")).strip()
        if not desc:
            raise SpecError(f"{where}: 'description' is required")
        item.setdefault("id", f"r{i + 1}")
        out.append(
            Risk(
                id=_require_id(item, "description", where, seen),
                description=desc,
                likelihood=int(_num(item.get("likelihood"), 3, f"{where}.likelihood", 1, 5)),
                impact=int(_num(item.get("impact"), 3, f"{where}.impact", 1, 5)),
                mitigation=str(item.get("mitigation", "")).strip(),
                owner=str(item.get("owner", "")).strip(),
                burn_down_by=str(item.get("burn_down_by", "")).strip(),
            )
        )
    return out


def _parse_capabilities(raw: Any) -> list[Capability]:
    out, seen = [], set()
    known = {f.name for f in fields(Capability)}
    for i, item in enumerate(_as_list(raw)):
        where = f"capabilities[{i}]"
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping")
        _build(Capability, item, known, where)
        name = str(item.get("name") or item.get("id") or "").strip()
        if not name:
            raise SpecError(f"{where}: 'name' is required")
        moscow = str(item.get("moscow", "should")).strip().lower().replace("'", "")
        if moscow in ("won't", "wont have", "will not"):
            moscow = "wont"
        if moscow not in MOSCOW_ORDER:
            raise SpecError(
                f"{where}.moscow: {item.get('moscow')!r} is not one of {sorted(MOSCOW_ORDER)}"
            )
        effort = _num(item.get("effort"), 4.0, f"{where}.effort", 0.1, 1000)
        out.append(
            Capability(
                id=_require_id(item, "name", where, seen),
                name=name,
                description=str(item.get("description", "")).strip(),
                category=str(item.get("category", "Core")).strip() or "Core",
                personas=_as_str_list(item.get("personas")),
                moscow=moscow,
                value=_num(item.get("value"), 5.0, f"{where}.value", 1, 10),
                reach=_num(item.get("reach"), 50.0, f"{where}.reach", 0, 100),
                confidence=_num(item.get("confidence"), 0.7, f"{where}.confidence", 0.05, 1),
                effort=effort,
                time_criticality=_num(
                    item.get("time_criticality"), 5.0, f"{where}.time_criticality", 1, 10
                ),
                risk_reduction=_num(
                    item.get("risk_reduction"), 3.0, f"{where}.risk_reduction", 1, 10
                ),
                risk=int(_num(item.get("risk"), 2, f"{where}.risk", 1, 5)),
                spike=bool(item.get("spike", False)),
                depends_on=_as_str_list(item.get("depends_on")),
                data=_as_str_list(item.get("data")),
                nfr=_as_str_list(item.get("nfr")),
                acceptance=_as_str_list(item.get("acceptance")),
                pin=str(item.get("pin", "")).strip(),
                notes=str(item.get("notes", "")).strip(),
            )
        )
    if not out:
        raise SpecError("capabilities: at least one capability is required to build a map")
    return out


def _parse_constraints(raw: Any) -> Constraints:
    raw = raw or {}
    if not isinstance(raw, dict):
        raise SpecError("constraints: expected a mapping")
    known = {f.name for f in fields(Constraints)}
    _build(Constraints, raw, known, "constraints")
    team = []
    for i, item in enumerate(_as_list(raw.get("team"))):
        where = f"constraints.team[{i}]"
        if isinstance(item, str):
            item = {"role": item}
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping or a role name")
        _build(TeamRole, item, {"role", "count", "allocation"}, where)
        team.append(
            TeamRole(
                role=str(item.get("role", "Engineer")).strip() or "Engineer",
                count=_num(item.get("count"), 1.0, f"{where}.count", 0.1, 500),
                allocation=_num(item.get("allocation"), 1.0, f"{where}.allocation", 0.05, 1.0),
            )
        )
    if not team:
        team = [TeamRole(role="Engineer", count=3, allocation=1.0)]
    return Constraints(
        start_date=_as_date(raw.get("start_date"), "constraints.start_date"),
        release_cadence_weeks=int(
            _num(raw.get("release_cadence_weeks"), 6, "constraints.release_cadence_weeks", 1, 104)
        ),
        focus_factor=_num(raw.get("focus_factor"), 0.7, "constraints.focus_factor", 0.1, 1.0),
        team=team,
        horizon_versions=int(
            _num(raw.get("horizon_versions"), 4, "constraints.horizon_versions", 1, 12)
        ),
        budget=str(raw.get("budget", "")).strip(),
        tech_stack=_as_str_list(raw.get("tech_stack")),
        compliance=_as_str_list(raw.get("compliance")),
        hard_deadlines=_as_str_list(raw.get("hard_deadlines")),
    )


def _parse_versions(raw: Any) -> list[VersionSpec]:
    out, seen = [], set()
    for i, item in enumerate(_as_list(raw)):
        where = f"versions[{i}]"
        if isinstance(item, str):
            item = {"label": item}
        if not isinstance(item, dict):
            raise SpecError(f"{where}: expected a mapping or a version label")
        _build(VersionSpec, item, {"label", "name", "kind", "weeks", "goal", "status"}, where)
        label = str(item.get("label", "")).strip()
        if not label:
            raise SpecError(f"{where}: 'label' is required (e.g. v1.0)")
        if label in seen:
            raise SpecError(f"{where}: duplicate version label {label!r}")
        seen.add(label)
        weeks = item.get("weeks")
        status = str(item.get("status", "planned")).strip().lower() or "planned"
        if status not in VERSION_STATUS:
            raise SpecError(
                f"{where}.status: {status!r} is not one of {sorted(VERSION_STATUS)}"
            )
        out.append(
            VersionSpec(
                label=label,
                name=str(item.get("name", "")).strip(),
                kind=str(item.get("kind", "iterate")).strip().lower(),
                weeks=int(_num(weeks, 0, f"{where}.weeks", 1, 260)) if weeks else None,
                goal=str(item.get("goal", "")).strip(),
                status=status,
            )
        )
    return out


# --- public API -------------------------------------------------------------


def parse(raw: dict) -> Product:
    """Turn a parsed spec mapping into a validated :class:`Product`."""
    if not isinstance(raw, dict):
        raise SpecError("spec root: expected a mapping")

    version = raw.get("schema_version", SCHEMA_VERSION)
    try:
        version = int(version)
    except (TypeError, ValueError) as exc:
        raise SpecError(f"schema_version: expected an integer, got {version!r}") from exc
    if version > SCHEMA_VERSION:
        raise SpecError(
            f"schema_version {version} is newer than this tool supports ({SCHEMA_VERSION}). "
            "Upgrade version-scoper."
        )

    known_root = {
        "schema_version", "product", "personas", "metrics", "constraints", "versions",
        "data", "capabilities", "nfrs", "risks", "assumptions", "open_questions",
        "out_of_scope",
    }
    unknown = set(raw) - known_root
    if unknown:
        raise SpecError(f"spec root: unknown section(s) {sorted(unknown)}")

    pinfo = raw.get("product") or {}
    if not isinstance(pinfo, dict):
        raise SpecError("product: expected a mapping")
    known_product = {
        "name", "tagline", "problem", "goal", "vision", "target_market", "stakeholders",
    }
    unknown = set(pinfo) - known_product
    if unknown:
        raise SpecError(f"product: unknown field(s) {sorted(unknown)}")
    name = str(pinfo.get("name", "")).strip()
    if not name:
        raise SpecError("product.name is required — the output folder is named after it")
    goal = str(pinfo.get("goal", "")).strip()
    if not goal:
        raise SpecError(
            "product.goal is required — the versioning map is scoped to achieve a stated goal"
        )

    product = Product(
        name=name,
        tagline=str(pinfo.get("tagline", "")).strip(),
        problem=str(pinfo.get("problem", "")).strip(),
        goal=goal,
        vision=str(pinfo.get("vision", "")).strip(),
        target_market=str(pinfo.get("target_market", "")).strip(),
        stakeholders=_as_str_list(pinfo.get("stakeholders")),
        personas=_parse_personas(raw.get("personas")),
        metrics=_parse_metrics(raw.get("metrics")),
        constraints=_parse_constraints(raw.get("constraints")),
        versions=_parse_versions(raw.get("versions")),
        data=_parse_data(raw.get("data")),
        capabilities=_parse_capabilities(raw.get("capabilities")),
        nfrs=_parse_nfrs(raw.get("nfrs")),
        risks=_parse_risks(raw.get("risks")),
        assumptions=_as_str_list(raw.get("assumptions")),
        open_questions=_as_str_list(raw.get("open_questions")),
        out_of_scope=_as_str_list(raw.get("out_of_scope")),
    )
    _check_references(product)
    return product


def _check_references(product: Product) -> None:
    """Fail loudly on dangling ids — a silent typo would corrupt the whole map."""
    cap_ids = {c.id for c in product.capabilities}
    data_ids = {d.id for d in product.data}
    nfr_ids = {n.id for n in product.nfrs}
    persona_ids = {p.id for p in product.personas}
    labels = {v.label for v in product.versions}
    problems: list[str] = []

    for cap in product.capabilities:
        for dep in cap.depends_on:
            if dep not in cap_ids:
                problems.append(f"capability {cap.id!r} depends_on unknown capability {dep!r}")
            if dep == cap.id:
                problems.append(f"capability {cap.id!r} depends on itself")
        for ds in cap.data:
            if ds not in data_ids:
                problems.append(f"capability {cap.id!r} references unknown data source {ds!r}")
        for nid in cap.nfr:
            if nid not in nfr_ids:
                problems.append(f"capability {cap.id!r} references unknown nfr {nid!r}")
        for pid in cap.personas:
            if persona_ids and pid not in persona_ids:
                problems.append(f"capability {cap.id!r} references unknown persona {pid!r}")
        if cap.pin and labels and cap.pin not in labels:
            problems.append(f"capability {cap.id!r} is pinned to unknown version {cap.pin!r}")

    if problems:
        raise SpecError("Reference errors:\n  - " + "\n  - ".join(problems))


def load(path: str | Path) -> Product:
    """Read a YAML or JSON spec file from disk."""
    path = Path(path)
    if not path.exists():
        raise SpecError(f"spec file not found: {path}")
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SpecError(f"{path}: invalid JSON — {exc}") from exc
    else:
        if yaml is None:
            raise SpecError(
                "PyYAML is not installed; install it (pip install pyyaml) or use a .json spec"
            )
        try:
            raw = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise SpecError(f"{path}: invalid YAML — {exc}") from exc
    if raw is None:
        raise SpecError(f"{path}: file is empty")
    return parse(raw)


def _plain(obj: Any) -> Any:
    if is_dataclass(obj):
        return {k: _plain(v) for k, v in asdict(obj).items() if not k.startswith("_")}
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    return obj


def to_dict(product: Product) -> dict:
    """Round-trippable mapping: ``parse(to_dict(p))`` yields an equivalent product."""
    data = _plain(product)
    return {
        "schema_version": SCHEMA_VERSION,
        "product": {
            "name": data["name"],
            "tagline": data["tagline"],
            "problem": data["problem"],
            "goal": data["goal"],
            "vision": data["vision"],
            "target_market": data["target_market"],
            "stakeholders": data["stakeholders"],
        },
        "personas": data["personas"],
        "metrics": data["metrics"],
        "constraints": data["constraints"],
        "versions": data["versions"],
        "data": data["data"],
        "capabilities": data["capabilities"],
        "nfrs": data["nfrs"],
        "risks": data["risks"],
        "assumptions": data["assumptions"],
        "open_questions": data["open_questions"],
        "out_of_scope": data["out_of_scope"],
    }


def dump_yaml(product: Product) -> str:
    payload = to_dict(product)
    if yaml is None:  # pragma: no cover - JSON is a valid YAML subset
        return json.dumps(payload, indent=2)
    return yaml.safe_dump(payload, sort_keys=False, allow_unicode=True, width=100)
