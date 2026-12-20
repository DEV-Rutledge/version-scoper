---
name: map-new-product
description: Turn a free-form product description into a versioning map — a scored, dependency-aware, capacity-bounded release ladder (v0.1, v1.0, v1.1, v2.0…) delivered as a PDF and a Markdown document in a folder named after the product, with per-version exit criteria, success metrics and quality gates that development can be tracked against. Use when the user runs /map-new-product, or asks to scope, roadmap, version, phase or plan releases for a product, feature or project.
---

# Map a new product into a versioning map

The user gives you prose — a pitch, a brain dump, a spec, a transcript, a doc.
You turn it into a structured product spec, then a bundled engine turns that
spec into two documents plus a machine-readable plan.

**You do the judgment. The engine does the arithmetic.** Do not compute scores,
capacity, release dates or allocation yourself, and never hand-write the
documents — the engine's numbers are reproducible and yours are not.

## Workflow

### 1. Capture the input

Read everything the user gave you. Treat it as the source of truth. If they
pointed at files or a repo, read those too before extracting anything.

### 2. Extract the spec

Read `reference/spec-schema.md` for the field reference and
`reference/scoping-heuristics.md` for how to assign tiers, effort and scores.
Then write a spec YAML to a working path (default: `<product-slug>-spec.yaml`
in the current directory).

Extraction rules that matter:

- **The goal is an outcome, not a feature list.** The whole map is scoped
  backwards from it. If the user's text has no measurable outcome, derive the
  most defensible one from their problem statement and flag it in step 4.
- **Decompose to 8–20 capabilities.** Fewer than 8 and the map has nothing to
  sequence; more than 25 and the estimates are fiction. Split anything you
  estimated above ~10 person-weeks.
- **MoSCoW is relative to the goal, not to desirability.** A `must` is
  something without which the stated goal cannot be met. Most things people
  ask for are `should`. Be willing to mark genuinely valuable work `could` or
  `wont` — the cut line is the useful part of the document.
- **Every number you invent is an assumption.** Anything not stated by the user
  — effort, reach, confidence, team size, cadence — goes into the `assumptions`
  list in the user's own terms, so they can challenge it.
- **Write acceptance criteria as pass/fail statements.** These become the
  trackable definition of done. "Fast search" is not one; "results in under
  400 ms at p95 over 10k documents" is.
- **Spread the version markers.** Metrics get a `due` version, NFRs get a `due`
  version, risks get a `burn_down_by` version. A map where every marker lands
  on v1.0 cannot be tracked against.

### 3. Ask only what changes the plan

Ask **one** round of questions, at most four, using `AskUserQuestion`. Only ask
things that materially move the release ladder:

1. **Team and capacity** — how many people, and what fraction of their time.
   This sets every release boundary; guessing it wrong invalidates the map.
2. **The success metric** — how they will know the goal was met, if their text
   never said.
3. **Start date and release cadence** — only if they care about dates.
4. **One genuine ambiguity** from their text, if a wrong reading would change
   what lands in v1.0.

Everything else: pick a defensible default, record it as an assumption, and
move on. Do not interrogate the user for fields the engine can default. If the
user is absent or told you to proceed, skip the questions entirely and put
every guess in `assumptions`.

### 4. Validate, then build

Run from the skill directory (`$SKILL` below is this skill's own path):

```bash
python3 "$SKILL/scripts/build_map.py" validate <spec>.yaml
python3 "$SKILL/scripts/build_map.py" build <spec>.yaml -o <output-parent-dir>
```

On Windows, `python3` usually doesn't exist: use `python` (or `py -3`) instead.
If none of them runs, tell the user to install Python 3.10+ and `pip install pyyaml`.

`validate` fails loudly on dangling ids, dependency cycles and out-of-range
scores. Fix the spec and re-run until it passes — never work around a
validation error by deleting the scope that triggered it.

The build writes into `<output-parent-dir>/<Product Name>/`:

| File | What it is |
|---|---|
| `<slug>-versioning-map.pdf` | The document to circulate |
| `<slug>-versioning-map.md` | The same content, diffable, with mermaid charts and checkbox exit criteria |
| `<slug>-roadmap.json` | Machine-readable plan for tickets, dashboards or diffing two runs |
| `<slug>-spec.yaml` | The input that produced it — edit and rebuild rather than editing the documents |

### 5. Read the advisories before you report

The build prints planning advisories. **These are the point of the exercise.**
They are the engine telling you the plan does not hold together: a must-have
slipped past the MVP, a release is over or under capacity, large work carries
implausible confidence, a data dependency lands before it is available.

For each advisory, decide which it is:

- **A bad input of yours** — you overestimated effort, mis-tiered a capability,
  invented a team size. Fix the spec and rebuild.
- **A real finding about the product** — the MVP genuinely does not fit the
  team. Keep it, and lead with it when you report.

Never suppress an advisory by quietly tuning numbers until it disappears. A
map that always looks clean is worthless.

### 6. Report

Tell the user, briefly:

- Where the documents are.
- The release ladder: label, theme, dates, and what each version proves.
- The advisories that survived, and which are real findings versus your own
  input error.
- The assumptions you had to invent, so they know what to challenge first.

Then send the PDF and Markdown with `SendUserFile`.

## Tracking a product after the first map

The map is meant to be re-run, not archived. Tracking state lives in the spec
so it survives a rebuild:

```yaml
versions:
  - {label: v0.1, kind: prototype, status: shipped}
  - {label: v1.0, kind: mvp, status: in-progress}
  - {label: v1.1, kind: iterate}          # status defaults to planned
```

When the user reports progress, changed estimates or new scope: edit the saved
spec, rebuild, and show what moved. Statuses are `planned`, `in-progress`,
`shipped`, `cancelled`. Exit criteria render as checkboxes in the Markdown, so
the document doubles as the release checklist.

## Guardrails

- **Never edit the generated documents.** They are derived. Edit the spec and
  rebuild, or the next rebuild silently discards the user's changes.
- **Never invent user research.** Personas and jobs come from the user's text
  or from a question — not from what a product like this usually has.
- **If the input is too thin to scope** (no product, no discernible goal), say
  so and ask for the missing half. Do not generate a plausible-looking map for
  a product you had to imagine.
- **Do not `pip install` anything.** The engine is bundled and dependency-free
  apart from PyYAML. ReportLab, if present, only makes the PDF prettier; its
  absence is not an error.

## Reference

- `reference/spec-schema.md` — every field, its type, and what it means.
- `reference/scoping-heuristics.md` — how to estimate effort, assign MoSCoW
  tiers, set the scoring inputs, and choose the release ladder.
- `scripts/version_scoper/data/demo.yaml` — a full worked example spec.
