# Spec schema

The engine's input. YAML or JSON. Only `product.name`, `product.goal` and one
capability are required; everything else has a defensible default. Every id
reference is validated — a typo fails the build with the offending id rather
than silently dropping scope.

A full worked example lives at `scripts/version_scoper/data/demo.yaml`.

## Writing the YAML

Two things bite when generating this file:

- **A colon followed by a space inside an unquoted value is a YAML syntax
  error.** `description: One queue: read, group, tag` fails. Quote the value,
  or use a `>-` block. Descriptions and requirements are where this happens.
- **Use `>-` for anything over one line.** It folds the text and strips the
  trailing newline, which is what the renderers expect.

`validate` reports the offending line and column, so fix and re-run rather than
rewriting the section from scratch.

---

## `product` (required)

```yaml
product:
  name: Atlas Dispatch          # REQUIRED — the output folder is named after this
  tagline: One line a stranger would understand.
  problem: Whose pain, and what it costs them today.
  goal: >-                      # REQUIRED — an outcome, not a feature list
    Cut time-to-dispatch from 14 minutes to under 4 for pilot carriers.
  vision: Where this goes if it works.
  target_market: Who buys it.
  stakeholders: [VP Product, Head of Engineering]
```

## `personas`

Who the scope is for. Capabilities reference these by id; scope that traces to
no persona raises an advisory.

```yaml
personas:
  - id: dispatcher              # defaults to a slug of the name
    name: Dispatch Coordinator
    priority: primary           # primary | secondary
    description: Their context in a sentence or two.
    jobs: [What they hire the product to do]
```

## `metrics`

How the goal is measured, and **at which version it must be proven** — `due` is
what makes a metric a trackable version marker rather than an aspiration.

```yaml
metrics:
  - name: Median time-to-dispatch
    baseline: 14 min
    target: under 4 min
    due: v1.0                   # defaults to the MVP release
    instrumentation: How it gets measured
```

## `constraints`

Sets capacity, which is what turns a wish list into a version map.
Capacity per release = `FTE × release weeks × focus factor`.

```yaml
constraints:
  start_date: 2026-09-07        # omit for an undated map
  release_cadence_weeks: 6
  focus_factor: 0.68            # delivery time ÷ calendar time; 0.6–0.75 is realistic
  horizon_versions: 4           # how many releases to plan
  team:
    - {role: Senior Engineer, count: 3, allocation: 1.0}
    - {role: Designer, count: 1, allocation: 0.5}
  budget: ""
  tech_stack: [Postgres, FastAPI]
  compliance: [SOC 2 Type I]
  hard_deadlines: [Contract review, 2027-03-01]
```

## `versions` (optional)

Declare the ladder explicitly, or omit it and one is synthesized from
`horizon_versions`. A prototype rung is added automatically when any capability
is a spike or scores risk ≥ 4.

```yaml
versions:
  - {label: v0.1, name: Risk Burndown, kind: prototype, weeks: 3, status: shipped}
  - {label: v1.0, name: MVP, kind: mvp, status: in-progress}
  - {label: v1.1, name: Hardening, kind: iterate}
```

| Field | Meaning |
|---|---|
| `label` | Required. Any string: `v1.0`, `Alpha`, `Q3`. |
| `kind` | `prototype`, `mvp`, `iterate`, `expand`, `scale`. Decides what scope is *eligible* — see the archetype table below. |
| `weeks` | Overrides the cadence for this release. Prototypes default to half the cadence. |
| `goal` | Overrides the archetype's default release goal. |
| `status` | `planned` (default), `in-progress`, `shipped`, `cancelled`. Tracking state — keep it here so rebuilds preserve it. |

### Release archetypes

| Kind | Admits | Purpose |
|---|---|---|
| `prototype` | Only the risk-burndown closure: spikes, risk ≥ 4, and their dependencies | Retire assumptions before the build is funded |
| `mvp` | `must` only | Smallest coherent slice that achieves the goal |
| `iterate` | `must`, `should` | Convert first usage into retention |
| `expand` | everything remaining | Adjacent jobs, personas, segments |
| `scale` | everything remaining | Cheap, fast and boring to operate |

## `data`

Feeds, APIs and systems the product reads from or writes to. `availability` is
the field that matters: anything not `available` landing in an early release
raises a schedule-risk advisory.

```yaml
data:
  - id: telematics
    name: Telematics / ELD feed
    kind: event-stream          # api | event-stream | database | file | saas | manual
    direction: inbound          # inbound | outbound | bidirectional
    entities: [VehiclePing, HoursOfService]
    owner: Samsara + Motive
    criticality: high           # low | medium | high
    availability: needs-contract  # available | needs-contract | needs-build | unknown
    notes: Motive requires a signed data addendum.
```

## `nfrs`

Quality gates, treated as release gates rather than scope. Cumulative: once a
gate is committed at a release it must hold in every release after it.

```yaml
nfrs:
  - id: map-latency
    name: Board freshness
    category: performance       # performance | security | availability | compliance |
                                # accessibility | observability | cost
    requirement: Positions are no more than 60 s stale at p95.
    due: v1.0                   # defaults to the first release needing it
    verification: Synthetic ping injected hourly; alert on p95 breach.
```

## `capabilities` (at least one required)

The scope itself — the atom the map allocates.

```yaml
capabilities:
  - id: board
    name: Live dispatch board
    description: One screen showing every truck, its state and its ETA.
    category: Core
    personas: [dispatcher]
    moscow: must                # must | should | could | wont
    value: 10                   # 1-10, value toward the goal
    reach: 100                  # 0-100, % of target users touched
    confidence: 0.75            # 0-1, confidence in these estimates
    effort: 8                   # PERSON-WEEKS of delivery, not calendar weeks
    time_criticality: 9         # 1-10, how fast the value decays if delayed
    risk_reduction: 4           # 1-10, risk retired / opportunity opened
    risk: 2                     # 1-5 delivery risk; 4+ pulls it into a prototype
    spike: false                # true also pulls it into a prototype release
    depends_on: [ingest]        # capability ids
    data: [telematics]          # data source ids
    nfr: [map-latency]          # nfr ids
    acceptance:                 # pass/fail statements; the trackable definition of done
      - Dispatcher sees all trucks and filters to available ones in under 3 seconds
    pin: ""                     # force into a release label, overriding the model
    notes: ""
```

`pin` is an escape hatch: it honours a human decision over the scoring model,
even when that breaks the capacity budget (which then raises an advisory).

## `risks`

`burn_down_by` is the version marker — the release by which the risk must be
retired. Risks without one raise an advisory.

```yaml
risks:
  - id: r1
    description: Telematics vendors throttle their APIs mid-pilot.
    likelihood: 3               # 1-5
    impact: 5                   # 1-5
    mitigation: Vendor-agnostic ingestion plus a recorded-fixture replay harness.
    owner: Head of Engineering
    burn_down_by: v0.1
```

## Context lists

```yaml
assumptions:      [Things believed but not proven — put every number you invented here]
open_questions:   [What must be answered before this plan is safe]
out_of_scope:     [Declared non-goals; stating these is what stops scope creep]
```
