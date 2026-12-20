# /map-new-product

A Claude Code skill that turns a free-form product description into a **versioning map**:
a scored, dependency-aware, capacity-bounded release ladder — v0.1, v1.0, v1.1, v2.0 — with
per-version exit criteria, success metrics and quality gates you can track development against.

You paste prose. You get a folder named after your product containing a **PDF**, a **Markdown**
document, a machine-readable **JSON** plan, and the **spec** that generated them.

```
/map-new-product

ok so the idea is "Playtest" — indie studios run playtests and the feedback is a
total mess. Discord, google forms, people emailing screenshots. The producer spends
a day and a half every week collating it before anyone can act...
```

```
Playtest — versioning map built
  Cut the producer's weekly feedback collation from 1.5 days to under 2 hours, and have
  three design-partner studios run a complete playtest cycle end to end within four months.

  v0.1   SDK & Adoption Spike  ██████████████████····   6.0/7.3   pw    1 cap
  v1.0   One Inbox             ██████████████████····  16.0/19.6  pw   5 caps
  v1.1   Signal Over Noise     ██████████████████····   6.0/7.3   pw   2 caps
  v2.0   Reach                 ██████████████████····   6.0/7.3   pw   2 caps

  1 planning advisory
    ! Must-have 'Push to Jira and Linear' slipped past the MVP to v1.1 — either it is
      not really a must, or the MVP is under-resourced.
```

That last line is the point. The skill is not a document generator with a roadmap-shaped
template; it is a scoping engine that will tell you when your plan does not add up.

---

## Install

Copy the skill directory into any project, or into `~/.claude/skills/` to have it everywhere:

```bash
cp -r .claude/skills/map-new-product ~/.claude/skills/
```

That is the whole install. The scoping engine is bundled inside the skill, so the folder is
self-contained. `PyYAML` is the only requirement. `reportlab`, if present, produces the designed
PDF — cover page, release-ladder chart, styled tables; without it a built-in PDF writer produces
the same content in a plainer layout, so a PDF is always produced.

## How it splits the work

**Claude does the judgment.** Reading your prose, decomposing it into 8–20 capabilities,
inferring the platform work you did not mention, assigning MoSCoW tiers against your stated
goal, estimating effort, writing pass/fail acceptance criteria, and naming its own assumptions.

**The engine does the arithmetic.** Scoring, dependency ordering, capacity, allocation, the cut
line, the advisories, and both documents. None of that is done in-context, because it has to be
reproducible: the same spec always yields the same map, and you can diff two runs.

```
.claude/skills/map-new-product/
├── SKILL.md                       # the workflow Claude follows
├── reference/
│   ├── spec-schema.md             # every field, its type, what it means
│   └── scoping-heuristics.md      # how to estimate, tier, score and sequence
└── scripts/
    ├── build_map.py               # entry point
    └── version_scoper/            # the engine
```

## Tracking a product after the first map

The map is meant to be re-run, not archived. Tracking state lives in the spec, so a rebuild
preserves it:

```yaml
versions:
  - {label: v0.1, kind: prototype, status: shipped}
  - {label: v1.0, kind: mvp, status: in-progress}
  - {label: v1.1, kind: iterate}          # defaults to planned
```

Tell Claude what shipped, what changed, or what got added; it edits the spec and rebuilds. The
Markdown renders exit criteria as checkboxes, so the document doubles as the release checklist.

## How the scoping works

**Scoring.** Every capability is scored twice, then normalized to 0-100 across the portfolio
and blended:

- **RICE** = `(reach × value × confidence) / effort` — user value bought per person-week.
- **WSJF** = `(value + time criticality + risk reduction) / effort` — cost of delay per unit of work.

Two models, because each has a blind spot: RICE ignores urgency, WSJF ignores how many users
are actually touched.

**Sequencing.** Allocation walks the release ladder in order. Inside each release, candidates
are considered by MoSCoW tier, then dependency depth, then composite score — so a low-scoring
`Must` outranks a high-scoring `Could` even when it sits deeper in the graph. Nothing ships
before what it depends on: that is enforced separately, by skipping anything whose dependencies
are not yet committed. Scope is then greedily fitted against the release's capacity.

**Capacity.** `FTE × release weeks × focus factor`. The focus factor is the share of calendar
time that survives meetings, support and leave. Effort is in person-weeks of delivery.

**Release archetypes** decide what is even eligible:

| Kind | Admits | Purpose |
|---|---|---|
| `prototype` | The risk-burndown closure only — spikes, risk ≥ 4, and their dependencies | Retire assumptions before the build is funded |
| `mvp` | `must` only | Smallest coherent slice that achieves the goal |
| `iterate` | `must`, `should` | Convert first usage into retention |
| `expand` | everything remaining | Adjacent jobs, personas, segments |
| `scale` | everything remaining | Cheap, fast and boring to operate |

This is what stops an MVP quietly accumulating nice-to-haves, and what keeps a prototype from
turning into a delivery release.

**Advisories.** The planner audits its own output: must-haves that slipped past the MVP,
releases over or under capacity, large work estimated at implausible confidence, unresolved
data dependencies landing early, risks listed but never scheduled to be retired.

## What the documents contain

| Section | What it answers |
|---|---|
| Executive summary | What is being committed to, by when, at what confidence |
| Goal & success metrics | How you will know it worked, and at which version |
| Users & jobs to be done | Who each piece of scope is for |
| Release map & version markers | The ladder with dates and capacity; the trackable definition of done per release |
| Release detail | Per version: scope, rationale, acceptance and exit criteria, what just missed |
| Capability portfolio | Every candidate, scored and ranked, with its release |
| Dependency map | The graph, and the longest chain — the floor on your schedule |
| Data & integration map | Every feed and system, and the first release that needs it |
| Quality gates | NFRs as cumulative release gates rather than features |
| Cut line & deferred scope | What did not make it, and precisely why |
| Risk register | Exposure-ranked, each with the release that retires it |
| Planning advisories | Where the plan contradicts itself or is optimistic |
| Methodology | How the numbers were produced, and what the model does not do |

## Using the engine directly

The engine also stands alone, without Claude, for rebuilds and CI:

```bash
SKILL=.claude/skills/map-new-product

python3 $SKILL/scripts/build_map.py init -o my-product.yaml     # commented template
python3 $SKILL/scripts/build_map.py validate my-product.yaml    # check, print advisories
python3 $SKILL/scripts/build_map.py build my-product.yaml -o .  # generate documents
python3 $SKILL/scripts/build_map.py interview                   # terminal Q&A instead of prose
python3 $SKILL/scripts/build_map.py demo                        # bundled worked example
```

Flags: `-o/--outdir`, `-f/--formats` (`md,pdf,json,spec`), `--folder`.

Or install it as a package (`pip install -e ".[pdf]"`) for a `version-scoper` command, and use
it as a library:

```python
from version_scoper import load_spec, build_map

result = build_map(load_spec("my-product.yaml"), outdir="docs/")
print(result.folder, result.roadmap.warnings)
```

## Development

```bash
pip install -e ".[pdf,dev]"
python -m pytest -q
```

99 tests cover spec validation, the scoring models, allocation invariants (dependency order,
capacity limits, tier precedence, pinning), both PDF engines, the JSON export, the CLI, the
interview, and the skill's own contract — that its documented commands exist, that its entry
point runs from an arbitrary directory with nothing installed, and that tracking state survives
a rebuild.

## Limits

This is a scoping model, not a schedule. It assumes estimates are independent, that capacity is
fungible across roles, and that a release's scope is fixed at its start. It does not model
individual assignment, holidays, hiring ramp or partial delivery. Treat the release windows as
sizing, and re-run the map when the estimates change — which is the point of keeping the spec.
