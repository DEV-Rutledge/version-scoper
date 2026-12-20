# Scoping heuristics

How to turn prose into defensible numbers. The engine is only as good as these
inputs, and the inputs are the part that needs judgment.

---

## Decomposing prose into capabilities

Aim for **8–20 capabilities**. Below 8 there is nothing to sequence; above 25
the estimates are fiction dressed as precision.

A good capability is:

- **A user-visible outcome, or a platform piece something else needs.** Not a
  task ("write the schema"), not a theme ("make it fast").
- **Estimable in 2–10 person-weeks.** Anything larger is really several
  capabilities and hides its own risk — split it.
- **Independently describable as done.** If you cannot write a pass/fail
  acceptance criterion for it, it is a theme, not a capability.

Prose rarely names the platform work. Read for what the described features
*imply*: ingestion, auth, a data model, a mobile shell, an export path. Those
are usually the real dependencies and the real risk, and the user will not have
mentioned them.

## Effort

**Person-weeks of delivery time**, not calendar time. The focus factor already
accounts for meetings, support and interrupts — do not discount twice.

| Feel | Person-weeks |
|---|---|
| A screen over an existing model | 1–2 |
| A feature with new model, API and UI | 3–5 |
| A subsystem with an external integration | 5–8 |
| A new surface (mobile app shell, offline sync, billing) | 7–12 |

Estimate the whole thing: design, build, test, instrument, ship. If you find
yourself estimating above 10, split the capability instead.

## MoSCoW

Tier against **the stated goal**, not against how good the idea is. This is the
single judgment that most shapes the map, because the MVP admits only `must`.

- **`must`** — the goal is not achievable without it. Ask: if we shipped
  without this, would the goal metric still move? If yes, it is not a must.
- **`should`** — real value, but the goal survives a release without it.
  Most things live here.
- **`could`** — worth doing when there is room. Nice-to-haves, second-order
  segments, convenience.
- **`wont`** — explicitly out of scope this horizon. Use it. A named exclusion
  is a decision; an unnamed one is scope creep waiting to happen.

A common failure is marking 12 of 14 capabilities `must`. If most of the
portfolio is a must, the tiering carries no information — re-read the goal and
be stricter.

## Scoring inputs

| Field | Ask yourself | Notes |
|---|---|---|
| `value` 1-10 | How much does this move the goal? | Reserve 9–10 for work the goal directly names. |
| `reach` 0-100 | What share of target users touch it? | An admin tool for one persona in five is not 100. |
| `confidence` 0-1 | How sure are the value and effort numbers? | Below 0.6 for anything genuinely novel. **Never above 0.9 on work over 8 person-weeks** — the engine flags that as optimism, correctly. |
| `time_criticality` 1-10 | How fast does the value decay if delayed? | High for competitive or deadline-bound work; low for internal tooling. |
| `risk_reduction` 1-10 | How much does shipping this retire risk or unlock later work? | High for foundational platform pieces everything depends on. |
| `risk` 1-5 | How likely is delivery to go wrong? | 4+ pulls it into a prototype release along with its dependencies. |

Set `spike: true` when the work exists to *answer a question* rather than to
deliver value — a technical probe, a research build, a vendor evaluation.

## Dependencies

Declare `depends_on` wherever one capability genuinely cannot ship first. The
engine enforces it absolutely and reports the longest chain, which is the floor
on your schedule no amount of hiring can lower.

Do not over-declare. "It would be nicer afterwards" is sequencing preference,
not a dependency — leave it to the scoring model. Over-declared dependencies
produce a map that looks constrained for no reason.

## The release ladder

Omit `versions` and let the engine synthesize one unless the user named their
own release scheme, in which case mirror their labels exactly.

The engine adds a prototype rung automatically when any capability is a spike
or scores risk ≥ 4. Let it — a timeboxed risk burndown ahead of the MVP is
almost always the right shape when there is real unknown, and its output is
decisions, not features.

Set `horizon_versions` to 4 unless the user implies otherwise. Fewer than 3 and
there is no sequencing story; more than 6 and the later releases are fantasy.

## Version markers

The markers are what makes the map trackable. Spread them deliberately:

- **Metrics** (`due`) — the MVP should prove the headline goal metric. Later
  releases prove second-order metrics: retention, efficiency, cost.
- **Quality gates** (`nfrs.due`) — put the ones the goal depends on at the MVP
  (latency the user will feel, the security posture that gates launch). Defer
  operational maturity to `iterate` and `scale`.
- **Risks** (`burn_down_by`) — the highest-exposure risks belong at the
  prototype. A risk retired after the MVP was never really a risk to the MVP.

If every marker lands on one version, the map has one milestone and cannot be
tracked. Rebalance.

## Acceptance criteria

These become the checkbox definition of done in both documents, so write them
as statements that are unambiguously true or false on the day.

- Bad: "Search is fast." → Good: "Results return in under 400 ms at p95 over a
  10k-document corpus."
- Bad: "Drivers can use it offline." → Good: "Accepting a load and capturing
  proof of delivery both complete with airplane mode on, and sync when signal
  returns."

Two to four per capability. If you cannot write one, you do not yet understand
the capability well enough to estimate it.

## Assumptions

Every number the user did not give you is an assumption. Write them in the
user's own vocabulary, concretely enough to be argued with:

- Good: "Effort assumes the team stays at six people with no hiring ramp."
- Good: "Assumes pilot customers already run one of the two supported vendors."
- Useless: "Assumes estimates are accurate."

This list is the first thing a reader should challenge. Make it easy for them.
