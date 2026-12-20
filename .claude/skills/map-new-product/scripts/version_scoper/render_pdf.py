"""PDF renderer.

Uses ReportLab when it is installed. When it is not, falls back to a small
built-in PDF writer (:mod:`version_scoper.pdf_fallback`) so that a PDF is always
produced — the fallback is plainer, not absent.
"""

from __future__ import annotations

from pathlib import Path

from . import narrative as nr
from .models import MOSCOW_LABEL, VERSION_KINDS, VERSION_STATUS, Roadmap

try:
    from reportlab.lib import colors
    from reportlab.lib.enums import TA_LEFT
    from reportlab.lib.pagesizes import LETTER
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import inch
    from reportlab.platypus import (
        BaseDocTemplate,
        Frame,
        KeepTogether,
        NextPageTemplate,
        PageBreak,
        PageTemplate,
        Paragraph,
        Spacer,
        Table,
        TableStyle,
    )
    from reportlab.graphics.shapes import Drawing, Rect, String

    HAVE_REPORTLAB = True
except ImportError:  # pragma: no cover - exercised on bare installs
    HAVE_REPORTLAB = False


INK = "#1a1d23"
MUTED = "#5b6472"
ACCENT = "#1f4e79"
ACCENT_LIGHT = "#e8eef5"
RULE = "#c9d2dd"

KIND_COLORS = {
    "prototype": "#7a5195",
    "mvp": "#1f4e79",
    "iterate": "#2f7d5f",
    "expand": "#a5651b",
    "scale": "#4a5568",
}


def render(roadmap: Roadmap, path: str | Path) -> Path:
    """Write the versioning map to ``path``. Returns the path written."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not HAVE_REPORTLAB:  # pragma: no cover
        from .pdf_fallback import render as render_basic

        return render_basic(roadmap, path)
    _render_reportlab(roadmap, path)
    return path


# --- reportlab implementation ----------------------------------------------


def _styles() -> dict:
    base = getSampleStyleSheet()
    s = {}
    s["title"] = ParagraphStyle(
        "vsTitle", parent=base["Title"], fontName="Helvetica-Bold", fontSize=28,
        leading=32, textColor=colors.HexColor(INK), alignment=TA_LEFT, spaceAfter=6,
    )
    s["subtitle"] = ParagraphStyle(
        "vsSubtitle", parent=base["Normal"], fontName="Helvetica", fontSize=13,
        leading=17, textColor=colors.HexColor(MUTED), spaceAfter=18,
    )
    s["h1"] = ParagraphStyle(
        "vsH1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=15,
        leading=19, textColor=colors.HexColor(ACCENT), spaceBefore=16, spaceAfter=7,
    )
    s["h2"] = ParagraphStyle(
        "vsH2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=11.5,
        leading=15, textColor=colors.HexColor(INK), spaceBefore=11, spaceAfter=4,
    )
    s["h3"] = ParagraphStyle(
        "vsH3", parent=base["Heading3"], fontName="Helvetica-Bold", fontSize=9.5,
        leading=13, textColor=colors.HexColor(MUTED), spaceBefore=8, spaceAfter=3,
    )
    s["body"] = ParagraphStyle(
        "vsBody", parent=base["BodyText"], fontName="Helvetica", fontSize=9.5,
        leading=13.5, textColor=colors.HexColor(INK), spaceAfter=6,
    )
    s["small"] = ParagraphStyle(
        "vsSmall", parent=s["body"], fontSize=8, leading=11,
        textColor=colors.HexColor(MUTED),
    )
    s["bullet"] = ParagraphStyle(
        "vsBullet", parent=s["body"], leftIndent=12, bulletIndent=2, spaceAfter=3,
    )
    s["checkbox"] = ParagraphStyle(
        "vsCheckbox", parent=s["body"], leftIndent=24, bulletIndent=2, spaceAfter=4,
        bulletFontName="Helvetica", bulletFontSize=9,
    )
    s["cell"] = ParagraphStyle(
        "vsCell", parent=base["BodyText"], fontName="Helvetica", fontSize=7.6,
        leading=9.6, textColor=colors.HexColor(INK), spaceAfter=0,
    )
    s["cellhead"] = ParagraphStyle(
        "vsCellHead", parent=s["cell"], fontName="Helvetica-Bold",
        textColor=colors.white,
    )
    s["callout"] = ParagraphStyle(
        "vsCallout", parent=s["body"], fontSize=10, leading=14.5, leftIndent=10,
        rightIndent=10, spaceBefore=6, spaceAfter=6,
    )
    return s


def _xml(text: object) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def _md_inline(text: str) -> str:
    """Support the small amount of inline markdown the narrative module emits."""
    out = _xml(text)
    parts = out.split("**")
    if len(parts) > 1:
        out = "".join(
            part if i % 2 == 0 else f"<b>{part}</b>" for i, part in enumerate(parts)
        )
    parts = out.split("_")
    if len(parts) > 2 and len(parts) % 2 == 1:
        out = "".join(
            part if i % 2 == 0 else f"<i>{part}</i>" for i, part in enumerate(parts)
        )
    return out


def _table(headers, rows, widths, styles, aligns=None, zebra=True):
    if not rows:
        return Paragraph("<i>None recorded.</i>", styles["small"])
    data = [[Paragraph(_xml(h), styles["cellhead"]) for h in headers]]
    for row in rows:
        data.append([Paragraph(_md_inline(str(c)), styles["cell"]) for c in row])
    table = Table(data, colWidths=widths, repeatRows=1, hAlign="LEFT")
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(ACCENT)),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor(RULE)),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(RULE)),
    ]
    if zebra:
        for i in range(1, len(data)):
            if i % 2 == 0:
                cmds.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f5f7fa")))
    for col, align in enumerate(aligns or []):
        if align:
            cmds.append(("ALIGN", (col, 0), (col, -1), align.upper()))
    table.setStyle(TableStyle(cmds))
    return table


def _bullets(items, styles, empty="None recorded.", checkbox=False):
    """Bulleted list. ``checkbox`` renders a tick box the reader can mark off,
    matching the ``- [ ]`` checkboxes in the Markdown edition."""
    if not items:
        return [Paragraph(f"<i>{_xml(empty)}</i>", styles["small"])]
    style = styles["checkbox" if checkbox else "bullet"]
    marker = "[  ]" if checkbox else "\u2022"
    return [Paragraph(_md_inline(str(i)), style, bulletText=marker) for i in items]


def _fit(text: str, max_width: float, size: float, font: str = "Helvetica-Bold") -> str:
    """Ellipsize to fit a fixed-width label slot."""
    from reportlab.pdfbase.pdfmetrics import stringWidth

    if stringWidth(text, font, size) <= max_width:
        return text
    while text and stringWidth(text + "…", font, size) > max_width:
        text = text[:-1]
    return text.rstrip() + "…"


def _timeline(roadmap: Roadmap, width: float) -> "Drawing":
    """Horizontal bar per release, scaled to its length in weeks."""
    releases = roadmap.releases
    row_h, pad_top = 26, 16
    height = pad_top + row_h * len(releases) + 8
    d = Drawing(width, height)
    total_weeks = sum(r.weeks for r in releases) or 1
    label_w = 126.0
    track = width - label_w - 8
    x = label_w
    d.add(String(0, height - 10, "Release ladder", fontName="Helvetica-Bold", fontSize=8,
                 fillColor=colors.HexColor(MUTED)))

    cursor = 0.0
    for i, plan in enumerate(releases):
        y = height - pad_top - (i + 1) * row_h + 6
        bar_w = max(track * plan.weeks / total_weeks, 26.0)
        color = colors.HexColor(KIND_COLORS.get(plan.kind, ACCENT))
        d.add(Rect(x + cursor, y, bar_w, 15, fillColor=color, strokeColor=None))
        d.add(String(2, y + 4, _fit(f"{plan.label}  {plan.name}", label_w - 6, 7.5),
                     fontName="Helvetica-Bold", fontSize=7.5,
                     fillColor=colors.HexColor(INK)))
        inner = f"{plan.weeks}w · {nr.fmt_caps(len(plan.capability_ids))}"
        if bar_w > 74:
            d.add(String(x + cursor + 5, y + 4.5, inner, fontName="Helvetica",
                         fontSize=7, fillColor=colors.white))
        else:
            d.add(String(x + cursor + bar_w + 4, y + 4.5, inner, fontName="Helvetica",
                         fontSize=7, fillColor=colors.HexColor(MUTED)))
        if plan.start_date:
            d.add(String(x + cursor, y - 8, nr.fmt_date(plan.start_date),
                         fontName="Helvetica", fontSize=6.5,
                         fillColor=colors.HexColor(MUTED)))
        cursor += bar_w + 2
    return d


def _capacity_bar(plan, width: float) -> "Drawing":
    """Committed vs available person-weeks. The label sits clear of the track."""
    d = Drawing(width, 16)
    track = width * 0.5
    d.add(Rect(0, 2, track, 10, fillColor=colors.HexColor("#e9edf2"), strokeColor=None))
    frac = min(plan.utilization / 100.0, 1.0) if plan.capacity else 0
    over = plan.utilization > 100
    fill = colors.HexColor("#b3261e" if over else KIND_COLORS.get(plan.kind, ACCENT))
    if frac > 0:
        d.add(Rect(0, 2, track * frac, 10, fillColor=fill, strokeColor=None))
    label = f"{plan.committed:g} / {plan.capacity:g} pw committed ({plan.utilization:.0f}%)"
    d.add(String(track + 8, 4.5, label, fontName="Helvetica", fontSize=7.5,
                 fillColor=colors.HexColor("#b3261e" if over else MUTED)))
    return d


def _document(path: Path, roadmap: Roadmap):
    """Build the page-templated document.

    The class is defined inside the function on purpose: its base class only
    exists when ReportLab is installed, and a module-level definition would
    make this module fail to import on a bare install — taking the built-in
    fallback engine down with it.
    """

    class _Doc(BaseDocTemplate):
        def __init__(self, path, roadmap, **kw):
            self.roadmap = roadmap
            super().__init__(str(path), pagesize=LETTER, **kw)
            frame = Frame(
                0.85 * inch, 0.85 * inch,
                LETTER[0] - 1.7 * inch, LETTER[1] - 1.75 * inch,
                id="body", showBoundary=0,
            )
            cover = Frame(
                0.85 * inch, 0.85 * inch,
                LETTER[0] - 1.7 * inch, LETTER[1] - 1.7 * inch,
                id="cover", showBoundary=0,
            )
            self.addPageTemplates([
                PageTemplate(id="cover", frames=[cover], onPage=self._cover_furniture),
                PageTemplate(id="body", frames=[frame], onPage=self._furniture),
            ])

        def _cover_furniture(self, canvas, doc):
            canvas.saveState()
            canvas.setFillColor(colors.HexColor(ACCENT))
            canvas.rect(0, LETTER[1] - 0.32 * inch, LETTER[0], 0.32 * inch, stroke=0, fill=1)
            canvas.restoreState()

        def _furniture(self, canvas, doc):
            canvas.saveState()
            name = self.roadmap.product.name
            canvas.setFont("Helvetica", 7.5)
            canvas.setFillColor(colors.HexColor(MUTED))
            canvas.drawString(0.85 * inch, LETTER[1] - 0.62 * inch,
                              f"{name} — Product Versioning Map")
            canvas.drawRightString(
                LETTER[0] - 0.85 * inch, LETTER[1] - 0.62 * inch, self.roadmap.generated_at
            )
            canvas.setStrokeColor(colors.HexColor(RULE))
            canvas.setLineWidth(0.5)
            rule_y = LETTER[1] - 0.72 * inch
            canvas.line(0.85 * inch, rule_y, LETTER[0] - 0.85 * inch, rule_y)
            canvas.line(0.85 * inch, 0.72 * inch, LETTER[0] - 0.85 * inch, 0.72 * inch)
            canvas.drawString(0.85 * inch, 0.56 * inch,
                              f"Generated by {nr.TOOL_NAME} v{self.roadmap.tool_version}")
            canvas.drawRightString(LETTER[0] - 0.85 * inch, 0.56 * inch, f"Page {doc.page - 1}")
            canvas.restoreState()

    return _Doc(
        path, roadmap,
        title=f"{roadmap.product.name} — Product Versioning Map",
        author=nr.TOOL_NAME, subject=roadmap.product.goal,
    )


def _render_reportlab(roadmap: Roadmap, path: Path) -> None:
    p = roadmap.product
    s = _styles()
    stats = nr.portfolio_stats(roadmap)
    assigned = nr.assignment_map(roadmap)
    by_id = {c.id: c for c in p.capabilities}
    width = LETTER[0] - 1.7 * inch
    story = []

    def h1(text):
        story.append(Paragraph(_xml(text), s["h1"]))

    def h2(text):
        story.append(Paragraph(_xml(text), s["h2"]))

    def body(text, style="body"):
        story.append(Paragraph(_md_inline(str(text)), s[style]))

    # --- cover --------------------------------------------------------------
    story.append(Spacer(1, 0.9 * inch))
    story.append(Paragraph(_xml(p.name), s["title"]))
    story.append(Paragraph("Product Versioning Map", s["subtitle"]))
    if p.tagline:
        story.append(Paragraph(_xml(p.tagline), s["callout"]))

    goal_tbl = Table(
        [[Paragraph(f"<b>Goal</b><br/>{_xml(p.goal)}", s["callout"])]],
        colWidths=[width],
    )
    goal_tbl.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor(ACCENT_LIGHT)),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor(ACCENT)),
        ("TOPPADDING", (0, 0), (-1, -1), 10),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
    ]))
    story.append(goal_tbl)
    story.append(Spacer(1, 0.3 * inch))

    facts = [
        ["Planning horizon", f"{stats['releases']} releases / {stats['horizon_weeks']} weeks"],
        ["Team", f"{stats['fte']:g} FTE — "
                 + ", ".join(f"{r.count:g}x {r.role}" for r in p.constraints.team)],
        ["Usable capacity", f"{stats['capacity']:g} person-weeks "
                            f"@ {p.constraints.focus_factor:.0%} focus factor"],
        ["Candidate scope", f"{stats['capabilities']} capabilities / "
                            f"{stats['total_effort']:g} person-weeks estimated"],
        ["Scheduled", f"{stats['scheduled']} capabilities ({stats['coverage']:.0f}% of effort)"],
    ]
    if p.target_market:
        facts.append(["Target market", p.target_market])
    if p.constraints.compliance:
        facts.append(["Compliance", ", ".join(p.constraints.compliance)])
    if p.stakeholders:
        facts.append(["Stakeholders", ", ".join(p.stakeholders)])
    facts.append(["Generated", f"{roadmap.generated_at} by {nr.TOOL_NAME} "
                               f"v{roadmap.tool_version}"])
    story.append(_table(["Field", "Value"], facts, [1.55 * inch, width - 1.55 * inch], s))
    story.append(Spacer(1, 0.25 * inch))
    story.append(_timeline(roadmap, width))

    story.append(NextPageTemplate("body"))
    story.append(PageBreak())

    # --- 1 exec summary -----------------------------------------------------
    h1("1. Executive Summary")
    for para in nr.executive_summary(roadmap):
        body(para)

    # --- 2 goal & metrics ---------------------------------------------------
    h1("2. Product Goal & Success Metrics")
    if p.problem:
        body(f"**Problem.** {p.problem}")
    body(f"**Goal.** {p.goal}")
    if p.vision:
        body(f"**Vision.** {p.vision}")
    h2("Success metrics")
    story.append(_table(
        ["Metric", "Baseline", "Target", "Proven by", "Instrumentation"],
        [[m.name, m.baseline, m.target or "—", m.due or "—", m.instrumentation or "—"]
         for m in p.metrics],
        [1.6 * inch, 0.95 * inch, 1.15 * inch, 0.8 * inch, width - 4.5 * inch], s,
    ))

    # --- 3 users ------------------------------------------------------------
    h1("3. Users & Jobs to Be Done")
    if p.personas:
        for persona in p.personas:
            h2(f"{persona.name} ({persona.priority})")
            if persona.description:
                body(persona.description)
            story.extend(_bullets(persona.jobs, s, "No jobs recorded."))
            served = [
                c.name for c in p.capabilities
                if persona.id in c.personas
                and assigned.get(c.id) not in (None, "Backlog", "Out of scope")
            ]
            body(f"Served by {len(served)} scheduled capabilities.", "small")
    else:
        body("No personas recorded — scope in this map is not traceable to a user.", "small")

    # --- 4 release map ------------------------------------------------------
    h1("4. Release Map at a Glance")
    story.append(_table(
        ["Release", "Theme", "Window", "Scope", "Committed", "Capacity", "Util."],
        [[r.label, r.name, nr.fmt_window(r), nr.fmt_caps(len(r.capability_ids)),
          nr.fmt_pw(r.committed), nr.fmt_pw(r.capacity), f"{r.utilization:.0f}%"]
         for r in roadmap.releases],
        [0.55 * inch, 1.5 * inch, 1.65 * inch, 0.62 * inch, 0.78 * inch, 0.72 * inch,
         width - 5.82 * inch], s,
    ))

    h2("Version markers")
    body(
        "The trackable definition of done for each release. Tracking state lives in the "
        "spec, so it survives a rebuild."
    )
    story.append(_table(
        ["Release", "Status", "Ships by", "Exit criteria", "Metrics proven", "Gates added"],
        [[r.label, VERSION_STATUS.get(r.status, r.status), nr.fmt_date(r.end_date),
          f"{len(r.exit_criteria)} to satisfy", ", ".join(r.metrics) or "—",
          ", ".join((p.nfr(n).name if p.nfr(n) else n) for n in r.nfr_gates) or "—"]
         for r in roadmap.releases],
        [0.55 * inch, 0.72 * inch, 0.85 * inch, 0.85 * inch, 1.6 * inch,
         width - 4.57 * inch], s,
    ))

    # --- 5 release detail ---------------------------------------------------
    h1("5. Release Detail")
    for idx, plan in enumerate(roadmap.releases, start=1):
        block = [
            Paragraph(_xml(f"5.{idx}  {plan.label} — {plan.name}"), s["h2"]),
            Paragraph(
                _xml(f"{plan.kind} · {VERSION_STATUS.get(plan.status, plan.status)} · "
                     f"{nr.fmt_window(plan)} · {plan.weeks} weeks"),
                s["h3"],
            ),
            _capacity_bar(plan, width),
            Paragraph(_md_inline(f"**Release goal.** {plan.goal}"), s["body"]),
            Paragraph(_xml(VERSION_KINDS.get(plan.kind, "")), s["small"]),
        ]
        story.append(KeepTogether(block))
        body(nr.release_rationale(roadmap, plan))

        story.append(Paragraph("Scope", s["h3"]))
        story.append(_table(
            ["ID", "Capability", "Tier", "Effort", "Score", "Depends on"],
            [[by_id[cid].id, by_id[cid].name,
              MOSCOW_LABEL[by_id[cid].moscow].replace(" (this horizon)", ""),
              nr.fmt_pw(by_id[cid].effort), f"{roadmap.scores[cid].composite:.0f}",
              ", ".join(by_id[d].name for d in by_id[cid].depends_on) or "—"]
             for cid in plan.capability_ids],
            [0.85 * inch, 1.85 * inch, 0.6 * inch, 0.62 * inch, 0.5 * inch,
             width - 4.42 * inch], s,
        ))
        story.append(Paragraph(
            "Exit criteria — not done until every box is ticked", s["h3"]
        ))
        story.extend(_bullets(plan.exit_criteria, s, checkbox=True))
        if plan.data_first_needed:
            names = [(p.data_source(d).name if p.data_source(d) else d)
                     for d in plan.data_first_needed]
            body(f"Data / integrations first required here: {', '.join(names)}", "small")
        cutline = sorted(plan.cutline, key=lambda d: roadmap.scores[d.capability_id].rank)[:12]
        if cutline:
            story.append(Paragraph("Considered and not included", s["h3"]))
            story.append(_table(
                ["Capability", "Tier", "Effort", "Reason"],
                [[by_id[d.capability_id].name,
                  MOSCOW_LABEL[by_id[d.capability_id].moscow].replace(" (this horizon)", ""),
                  nr.fmt_pw(by_id[d.capability_id].effort), d.reason] for d in cutline],
                [1.7 * inch, 0.6 * inch, 0.62 * inch, width - 2.92 * inch], s,
            ))
        story.append(Spacer(1, 6))

    # --- 6 portfolio --------------------------------------------------------
    h1("6. Capability Portfolio & Scoring")
    body(
        "Ranked by composite score. Tier (MoSCoW) outranks score during allocation — a "
        "high-scoring Could still waits behind a low-scoring Must."
    )
    ranked = sorted(p.capabilities, key=lambda c: roadmap.scores[c.id].rank)
    story.append(_table(
        nr.CAPABILITY_HEADERS,
        [nr.capability_row(roadmap, c, assigned.get(c.id, "—")) for c in ranked],
        [0.95 * inch, 1.5 * inch, 0.48 * inch, 0.48 * inch, 0.48 * inch, 0.46 * inch,
         0.55 * inch, 0.46 * inch, 0.42 * inch, width - 5.78 * inch], s,
    ))

    # --- 7 dependencies -----------------------------------------------------
    h1("7. Dependency Map")
    dep_rows = [
        [cap.name, ", ".join(by_id[d].name for d in cap.depends_on),
         assigned.get(cap.id, "—")]
        for cap in p.capabilities if cap.depends_on
    ]
    story.append(_table(
        ["Capability", "Depends on", "Release"], dep_rows,
        [2.2 * inch, width - 3.4 * inch, 1.2 * inch], s,
    ))
    from .render_markdown import _critical_chain

    chain = _critical_chain(roadmap)
    if chain:
        body(f"**Longest dependency chain:** {' → '.join(chain)}")
        body(
            "This chain sets the floor on how early the last item in it can ship, "
            "independent of how much capacity is added.", "small",
        )

    # --- 8 data -------------------------------------------------------------
    h1("8. Data & Integration Map")
    first_needed = {}
    for plan in roadmap.releases:
        for ds_id in plan.data_first_needed:
            first_needed[ds_id] = plan.label
    story.append(_table(
        ["Source", "Kind", "Direction", "Entities", "Owner", "Avail.", "First needed"],
        [[d.name, d.kind, d.direction, ", ".join(d.entities) or "—", d.owner or "—",
          d.availability, first_needed.get(d.id, "not scheduled")] for d in p.data],
        [1.2 * inch, 0.88 * inch, 0.72 * inch, 1.35 * inch, 0.8 * inch, 0.85 * inch,
         width - 5.8 * inch], s,
    ))

    # --- 9 gates ------------------------------------------------------------
    h1("9. Quality Gates by Release")
    gate_rows = []
    for plan in roadmap.releases:
        for nfr_id in plan.nfr_gates:
            nfr = p.nfr(nfr_id)
            if nfr:
                gate_rows.append([plan.label, nfr.category, nfr.name, nfr.requirement,
                                  nfr.verification or "—"])
    story.append(_table(
        ["From", "Category", "Gate", "Requirement", "Verification"], gate_rows,
        [0.5 * inch, 0.9 * inch, 1.3 * inch, 1.8 * inch, width - 4.5 * inch], s,
    ))
    body("Gates are cumulative: once committed at a release they must hold in every "
         "release after it.", "small")

    # --- 10 cut line --------------------------------------------------------
    h1("10. Cut Line & Deferred Scope")
    if roadmap.beyond_horizon:
        h2("Beyond the planning horizon")
        story.append(_table(
            ["Capability", "Tier", "Effort", "Score", "Why it did not land"],
            [[by_id[d.capability_id].name,
              MOSCOW_LABEL[by_id[d.capability_id].moscow].replace(" (this horizon)", ""),
              nr.fmt_pw(by_id[d.capability_id].effort),
              f"{roadmap.scores[d.capability_id].composite:.0f}", d.reason]
             for d in sorted(roadmap.beyond_horizon,
                             key=lambda x: roadmap.scores[x.capability_id].rank)],
            [1.7 * inch, 0.6 * inch, 0.62 * inch, 0.5 * inch, width - 3.42 * inch], s,
        ))
    else:
        body("Every candidate capability is scheduled inside the horizon.")
    if roadmap.excluded:
        h2("Explicitly out of scope (won't have)")
        story.append(_table(
            ["Capability", "Reason"],
            [[by_id[d.capability_id].name, d.reason] for d in roadmap.excluded],
            [2.2 * inch, width - 2.2 * inch], s,
        ))
    if p.out_of_scope:
        h2("Declared non-goals")
        story.extend(_bullets(p.out_of_scope, s))

    # --- 11 risks -----------------------------------------------------------
    h1("11. Risk Register")
    story.append(_table(
        ["ID", "Risk", "L", "I", "Exp.", "Severity", "Mitigation", "Retired by"],
        [[r.id, r.description, r.likelihood, r.impact, r.exposure, r.severity,
          r.mitigation or "—", r.burn_down_by or "unscheduled"]
         for r in sorted(p.risks, key=lambda r: -r.exposure)],
        [0.4 * inch, 1.7 * inch, 0.26 * inch, 0.26 * inch, 0.36 * inch, 0.62 * inch,
         1.8 * inch, width - 5.4 * inch], s,
    ))

    # --- 12 assumptions -----------------------------------------------------
    h1("12. Assumptions & Open Questions")
    h2("Assumptions this map depends on")
    story.extend(_bullets(p.assumptions, s))
    h2("Open questions")
    story.extend(_bullets(p.open_questions, s))

    # --- 13 advisories ------------------------------------------------------
    h1("13. Planning Advisories")
    if roadmap.warnings:
        body("Generated by the planner from the spec itself. Each one is a place where the "
             "plan is internally inconsistent, optimistic, or under-specified.")
        story.extend(_bullets(roadmap.warnings, s))
    else:
        body("No advisories — the plan is internally consistent against the inputs given.")

    # --- 14 methodology -----------------------------------------------------
    h1("14. Appendix A — Methodology")
    for title, text in nr.METHODOLOGY:
        body(f"**{title}.** {text}")

    h1("Appendix B — Reproducing this document")
    body(f"version-scoper build {p.slug}-spec.yaml", "small")
    body(
        f"The spec used to generate this map is saved alongside it as {p.slug}-spec.yaml, "
        f"and the machine-readable plan as {p.slug}-roadmap.json.", "small",
    )

    _document(path, roadmap).build(story)
