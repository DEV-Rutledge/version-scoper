# map-new-product

A Claude Code skill. Give Claude a free-form product description — a pitch, a
brain dump, a transcript, a doc — and get back a **versioning map**: a scored,
dependency-aware, capacity-bounded release ladder (v0.1, v1.0, v1.1, v2.0) with
per-version exit criteria, success metrics and quality gates you can track
development against.

Output lands in a folder named after the product:

```
My Product/
├── my-product-versioning-map.pdf     the document to circulate
├── my-product-versioning-map.md      same content, diffable, checkbox exit criteria
├── my-product-roadmap.json           machine-readable plan
└── my-product-spec.yaml              the input — edit and rebuild, don't edit the docs
```

## Install

Drop this folder into either location:

| Location | Scope |
|---|---|
| `~/.claude/skills/map-new-product/` | every project |
| `<your-repo>/.claude/skills/map-new-product/` | that project, shared with the team via git |

That is the whole install — the scoping engine is bundled here, so this folder
is self-contained.

**Requirements:** Python 3.10+ and `PyYAML`. `reportlab` is optional: with it
you get the designed PDF (cover page, release-ladder chart, styled tables);
without it a built-in PDF writer produces the same content in a plainer layout,
so a PDF is always produced.

## Use

```
/map-new-product
```

...then paste whatever you have. Claude asks at most one short round of
questions — team size, the success metric, dates — and builds the documents.

To track progress afterwards, tell Claude what shipped. Release status lives in
the spec (`planned` / `in-progress` / `shipped` / `cancelled`), so rebuilding
preserves where delivery actually is.

## Using the engine without Claude

For rebuilds, scripting or CI:

```bash
python3 scripts/build_map.py init -o my-product.yaml     # commented template
python3 scripts/build_map.py validate my-product.yaml    # check, print advisories
python3 scripts/build_map.py build my-product.yaml -o .  # generate documents
python3 scripts/build_map.py interview                   # terminal Q&A instead of prose
python3 scripts/build_map.py demo                        # worked example, end to end
```

## What's here

| Path | What it is |
|---|---|
| `SKILL.md` | The workflow Claude follows |
| `reference/spec-schema.md` | Every spec field, its type and meaning |
| `reference/scoping-heuristics.md` | How to estimate, tier, score and sequence |
| `scripts/build_map.py` | Entry point |
| `scripts/version_scoper/` | The scoping engine |
| `scripts/version_scoper/data/demo.yaml` | A full worked example spec |

## What it actually does

Claude does the judgment: decomposing prose into 8–20 capabilities, inferring
the platform work nobody mentioned, tiering with MoSCoW against the stated
goal, estimating effort, and naming its own assumptions.

The engine does the arithmetic: RICE and WSJF scoring normalized across the
portfolio, dependency ordering, capacity (`FTE × weeks × focus factor`),
allocation against release archetypes, and the cut line — every capability that
misses a release records why.

It also audits its own output and reports where the plan does not hold
together: must-haves that slipped past the MVP, releases over or under
capacity, large work at implausible confidence, data dependencies landing
before they are available. Those advisories are the point — a map that always
looks clean is worthless.

**Limits.** This is a scoping model, not a schedule. It assumes estimates are
independent, capacity is fungible across roles, and a release's scope is fixed
at its start. It does not model individual assignment, holidays, hiring ramp or
partial delivery. Treat the release windows as sizing, and re-run when the
estimates change.
