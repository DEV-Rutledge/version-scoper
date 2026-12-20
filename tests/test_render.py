"""Document generation: the artifacts, their content, and the build folder."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

from version_scoper import build_map, render_markdown, render_pdf
from version_scoper.builder import safe_folder_name
from version_scoper.export import roadmap_to_dict
from version_scoper.pdf_fallback import parse_markdown, render as render_fallback, wrap
from version_scoper.planner import plan_roadmap


@pytest.fixture
def demo_roadmap(demo_product):
    roadmap = plan_roadmap(demo_product)
    roadmap.generated_at = "2026-01-01 00:00 UTC"
    roadmap.tool_version = "test"
    return roadmap


# --- markdown ---------------------------------------------------------------


def test_markdown_contains_every_section(demo_roadmap):
    md = render_markdown.render(demo_roadmap)
    for heading in [
        "# Atlas Dispatch — Product Versioning Map",
        "## 1. Executive Summary",
        "## 4. Release Map at a Glance",
        "## 5. Release Detail",
        "## 6. Capability Portfolio & Scoring",
        "## 7. Dependency Map",
        "## 8. Data & Integration Map",
        "## 9. Quality Gates by Release",
        "## 10. Cut Line & Deferred Scope",
        "## 11. Risk Register",
        "## 13. Planning Advisories",
        "## 14. Appendix A — Methodology",
    ]:
        assert heading in md


def test_markdown_lists_every_capability(demo_roadmap):
    md = render_markdown.render(demo_roadmap)
    for capability in demo_roadmap.product.capabilities:
        assert capability.name in md


def test_markdown_emits_mermaid_diagrams(demo_roadmap):
    md = render_markdown.render(demo_roadmap)
    assert "```mermaid" in md
    assert "gantt" in md
    assert "graph LR" in md


def test_markdown_tables_escape_pipes(make_product):
    product = make_product(
        [{"id": "a", "name": "A | B pipe", "moscow": "must", "effort": 1}]
    )
    control = make_product(
        [{"id": "a", "name": "A B pipe", "moscow": "must", "effort": 1}]
    )
    md = render_markdown.render(plan_roadmap(product))
    assert "A \\| B pipe" in md

    # An unescaped pipe would silently split its row into an extra column, so
    # every table row must have the same shape as the pipe-free control.
    def shapes(text):
        return [
            len(line.replace("\\|", "").split("|"))
            for line in text.splitlines()
            if line.startswith("|")
        ]

    assert shapes(md) == shapes(render_markdown.render(plan_roadmap(control)))


def test_markdown_handles_a_product_with_no_optional_sections(make_product):
    product = make_product([{"id": "a", "name": "Only", "moscow": "must", "effort": 2}])
    md = render_markdown.render(plan_roadmap(product))
    assert "_None recorded._" in md
    assert "No inter-capability dependencies were declared" in md


# --- pdf --------------------------------------------------------------------


def test_pdf_is_written_and_well_formed(demo_roadmap, tmp_path):
    path = render_pdf.render(demo_roadmap, tmp_path / "map.pdf")
    data = path.read_bytes()
    assert data.startswith(b"%PDF-")
    assert data.rstrip().endswith(b"%%EOF")
    assert len(data) > 10_000


@pytest.mark.skipif(not render_pdf.HAVE_REPORTLAB, reason="reportlab not installed")
def test_reportlab_pdf_carries_the_document_text(demo_roadmap, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    path = render_pdf.render(demo_roadmap, tmp_path / "map.pdf")
    with pymupdf.open(path) as doc:
        assert doc.page_count >= 5
        text = "".join(page.get_text() for page in doc)
    assert "Executive Summary" in text
    assert "Atlas Dispatch" in text
    assert "Risk Register" in text


def test_fallback_pdf_is_written_without_reportlab(demo_roadmap, tmp_path):
    path = render_fallback(demo_roadmap, tmp_path / "fallback.pdf")
    data = path.read_bytes()
    assert data.startswith(b"%PDF-")
    assert b"/Type /Catalog" in data
    assert data.rstrip().endswith(b"%%EOF")


def test_the_tool_works_at_all_without_reportlab(tmp_path):
    """A bare install must still build every artifact, PDF included.

    Run in a subprocess with reportlab blocked at import: a module-level
    reference to a ReportLab class would break the import chain and take the
    fallback engine down with it.
    """
    engine = Path(__file__).resolve().parents[1] / ".claude/skills/map-new-product/scripts"
    script = f"""
import sys
sys.path.insert(0, {str(engine)!r})

# A None entry in sys.modules makes "import reportlab" raise ImportError.
# (The old find_module/load_module hook stopped working in Python 3.12.)
for name in ("reportlab", "reportlab.lib", "reportlab.platypus", "reportlab.lib.pagesizes",
             "reportlab.lib.styles", "reportlab.lib.colors", "reportlab.lib.units",
             "reportlab.lib.enums", "reportlab.graphics", "reportlab.graphics.shapes"):
    sys.modules[name] = None

from version_scoper import build_map, load_spec, render_pdf
from version_scoper.cli import DATA

assert not render_pdf.HAVE_REPORTLAB, "reportlab should be blocked"
result = build_map(load_spec(DATA / "demo.yaml"), outdir={str(tmp_path)!r})
assert result.pdf_engine == "built-in"
pdf = next(f for f in result.files if f.suffix == ".pdf")
assert pdf.read_bytes().startswith(b"%PDF-")
print("OK")
"""
    proc = subprocess.run(
        [sys.executable, "-c", script], capture_output=True, text=True, encoding="utf-8", cwd=tmp_path
    )
    assert proc.returncode == 0, proc.stderr
    assert "OK" in proc.stdout


def test_fallback_pdf_is_readable(demo_roadmap, tmp_path):
    pymupdf = pytest.importorskip("pymupdf")
    path = render_fallback(demo_roadmap, tmp_path / "fallback.pdf")
    with pymupdf.open(path) as doc:
        assert doc.page_count >= 5
        text = "".join(page.get_text() for page in doc)
    assert "Executive Summary" in text
    assert "Atlas Dispatch" in text


def test_word_wrap_never_overflows_the_column():
    for line in wrap("the quick brown fox jumps over the lazy dog", "F1", 10, 100):
        from version_scoper.pdf_fallback import text_width

        assert text_width(line, "F1", 10) <= 100


def test_word_wrap_hard_splits_an_oversized_word():
    lines = wrap("supercalifragilisticexpialidocious", "F1", 10, 30)
    assert len(lines) > 1


def test_markdown_parser_recognizes_tables_and_headings():
    blocks = parse_markdown(
        "# Title\n\nSome text\n\n| A | B |\n|---|---|\n| 1 | 2 |\n\n- bullet\n"
    )
    kinds = [b[0] for b in blocks]
    assert kinds == ["h1", "p", "table", "bullet"]
    assert blocks[2][1] == ["A", "B"]
    assert blocks[2][2] == [["1", "2"]]


# --- json -------------------------------------------------------------------


def test_json_export_is_complete(demo_roadmap):
    payload = roadmap_to_dict(demo_roadmap)
    assert payload["product"]["name"] == "Atlas Dispatch"
    assert len(payload["releases"]) == len(demo_roadmap.releases)
    assert len(payload["scores"]) == len(demo_roadmap.product.capabilities)
    assert set(payload["assignments"]) == {c.id for c in demo_roadmap.product.capabilities}
    json.dumps(payload)  # must be serializable


# --- build orchestration ----------------------------------------------------


def test_build_creates_a_folder_named_after_the_product(demo_product, tmp_path):
    result = build_map(demo_product, outdir=tmp_path)
    assert result.folder == tmp_path / "Atlas Dispatch"
    names = sorted(f.name for f in result.files)
    assert names == [
        "atlas-dispatch-roadmap.json",
        "atlas-dispatch-spec.yaml",
        "atlas-dispatch-versioning-map.md",
        "atlas-dispatch-versioning-map.pdf",
    ]
    assert all(f.exists() and f.stat().st_size > 0 for f in result.files)


def test_build_honours_a_format_subset(demo_product, tmp_path):
    result = build_map(demo_product, outdir=tmp_path, formats=("md",))
    assert [f.suffix for f in result.files] == [".md"]


def test_build_is_idempotent(demo_product, tmp_path):
    first = build_map(demo_product, outdir=tmp_path, formats=("md",))
    first_text = first.files[0].read_text(encoding="utf-8")
    second = build_map(demo_product, outdir=tmp_path, formats=("md",))

    def strip(text):
        # Only the generated-at stamp may differ between runs.
        return "\n".join(x for x in text.splitlines() if "Generated by" not in x)

    assert strip(first_text) == strip(second.files[0].read_text(encoding="utf-8"))


def test_saved_spec_rebuilds_the_same_plan(demo_product, tmp_path):
    from version_scoper import load_spec

    result = build_map(demo_product, outdir=tmp_path)
    saved = next(f for f in result.files if f.suffix == ".yaml")
    rebuilt = plan_roadmap(load_spec(saved))
    original = result.roadmap
    assert [r.capability_ids for r in rebuilt.releases] == [
        r.capability_ids for r in original.releases
    ]


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Atlas Dispatch", "Atlas Dispatch"),
        ("Front/Back Office", "Front-Back Office"),
        ("Weird: Name?", "Weird- Name-"),
        ("   ", "product"),
        ("...", "product"),
    ],
)
def test_folder_names_are_safe(name, expected):
    assert safe_folder_name(name) == expected
