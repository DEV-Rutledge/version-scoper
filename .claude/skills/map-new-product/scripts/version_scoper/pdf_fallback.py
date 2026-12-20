"""Dependency-free PDF writer.

Used when ReportLab is not installed. It renders the *same* content as the
Markdown document by parsing that output and laying it out with the PDF core
fonts (Helvetica), so the two deliverables cannot disagree. The result is
plainer than the ReportLab rendering — no cover art, no charts — but it is a
real, complete, portable PDF with no third-party code involved.

Font metrics below are the standard Adobe AFM advance widths for codepoints
32-126, in 1/1000 em, which is what makes line breaking accurate.
"""

from __future__ import annotations

import re
import zlib
from pathlib import Path

from .models import Roadmap

# --- core font metrics ------------------------------------------------------

_REG_WIDTHS = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584,
)

_BOLD_WIDTHS = (
    278, 333, 474, 556, 556, 889, 722, 238, 333, 333, 389, 584, 278, 333, 278, 278,
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 333, 333, 584, 584, 584, 611,
    975, 722, 722, 722, 722, 667, 611, 778, 722, 278, 556, 722, 611, 833, 722, 778,
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 333, 278, 333, 584, 556,
    333, 556, 611, 556, 611, 556, 333, 611, 611, 278, 278, 556, 278, 889, 611, 611,
    611, 611, 389, 556, 333, 611, 556, 778, 556, 556, 500, 389, 280, 389, 584,
)

# Helvetica-Oblique shares Helvetica's advance widths.
_WIDTHS = {"F1": _REG_WIDTHS, "F2": _BOLD_WIDTHS, "F3": _REG_WIDTHS}
_FONT_NAMES = {"F1": "Helvetica", "F2": "Helvetica-Bold", "F3": "Helvetica-Oblique"}

PAGE_W, PAGE_H = 612.0, 792.0
MARGIN = 61.0
TOP = PAGE_H - 72.0
BOTTOM = 62.0
CONTENT_W = PAGE_W - 2 * MARGIN


def text_width(text: str, font: str, size: float) -> float:
    widths = _WIDTHS[font]
    total = 0
    for ch in text:
        code = ord(ch)
        total += widths[code - 32] if 32 <= code <= 126 else 500
    return total * size / 1000.0


def wrap(text: str, font: str, size: float, max_width: float) -> list[str]:
    """Greedy word wrap, with hard-splitting for words wider than the column."""
    words, lines, current = text.split(), [], ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if text_width(candidate, font, size) <= max_width or not current:
            if text_width(candidate, font, size) > max_width and not current:
                # single word too wide: hard split
                chunk = ""
                for ch in word:
                    if text_width(chunk + ch, font, size) > max_width and chunk:
                        lines.append(chunk)
                        chunk = ch
                    else:
                        chunk += ch
                current = chunk
                continue
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


# --- markdown -> blocks -----------------------------------------------------

_INLINE = re.compile(r"\*\*(.+?)\*\*|`(.+?)`")


def _clean(text: str) -> str:
    text = _INLINE.sub(lambda m: m.group(1) or m.group(2), text)
    text = re.sub(r"(?<![\w\\])_(.+?)_(?![\w])", r"\1", text)
    text = text.replace("\\|", "|").replace("&nbsp;", " ")
    text = re.sub(r"<[^>]+>", "", text)
    return text.strip()


def parse_markdown(md: str) -> list[tuple]:
    blocks: list[tuple] = []
    lines = md.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        if stripped.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].strip().startswith("```"):
                code.append(lines[i])
                i += 1
            i += 1
            if code and code[0].strip().startswith(("gantt", "graph")):
                blocks.append(("note", "[Diagram omitted in this rendering — see the "
                                       "Markdown edition for the rendered chart.]"))
            else:
                blocks.append(("code", code))
            continue

        if stripped.startswith("|") and i + 1 < len(lines) and set(
            lines[i + 1].strip().replace("|", "").replace(" ", "")
        ) <= {"-", ":"} and lines[i + 1].strip().startswith("|"):
            headers = [_clean(c) for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                rows.append([_clean(c) for c in lines[i].strip().strip("|").split("|")])
                i += 1
            blocks.append(("table", headers, rows))
            continue

        if stripped.startswith("#"):
            level = len(stripped) - len(stripped.lstrip("#"))
            blocks.append((f"h{min(level, 3)}", _clean(stripped.lstrip("#"))))
        elif stripped.startswith("- "):
            blocks.append(("bullet", _clean(stripped[2:])))
        elif stripped.startswith(">"):
            blocks.append(("note", _clean(stripped.lstrip(">"))))
        elif stripped.startswith("**") and stripped.endswith("**") and stripped.count("**") == 2:
            blocks.append(("h3", _clean(stripped)))
        elif stripped:
            text = _clean(stripped)
            if text:
                blocks.append(("p", text))
        i += 1
    return blocks


def _column_widths(natural: list[float]) -> list[float]:
    """Fit columns to the page, shrinking only the ones that are actually wide.

    Water-filling: every column that fits inside an equal share keeps its
    natural width, and the slack it leaves is redistributed to the columns that
    want more. Splitting the overflow evenly instead would wrap short headings
    like "Baseline" while a prose column still had room to spare.
    """
    widths = [0.0] * len(natural)
    pending = set(range(len(natural)))
    remaining = CONTENT_W
    while pending:
        share = remaining / len(pending)
        fits = [c for c in pending if natural[c] <= share]
        if not fits:
            for c in pending:
                widths[c] = share
            break
        for c in fits:
            widths[c] = natural[c]
            remaining -= natural[c]
        pending -= set(fits)
    return widths


# --- pdf writing ------------------------------------------------------------


def _escape(text: str) -> bytes:
    out = bytearray()
    for ch in text:
        code = ord(ch)
        if ch in "()\\":
            out += b"\\" + ch.encode("latin-1")
        elif 32 <= code <= 126:
            out += ch.encode("latin-1")
        elif code in (0x2014, 0x2013):
            out += b"-"
        elif code == 0x2192:
            out += b"->"
        elif code in (0x2018, 0x2019):
            out += b"'"
        elif code in (0x201C, 0x201D):
            out += b'"'
        else:
            try:
                out += ("\\%03o" % ord(ch.encode("latin-1").decode("latin-1"))).encode()
            except (UnicodeEncodeError, UnicodeDecodeError):
                out += b"?"
    return bytes(out)


class _Writer:
    """Accumulates page content streams and serializes a minimal PDF 1.4 file."""

    def __init__(self, title: str, footer: str):
        self.title = title
        self.footer = footer
        self.pages: list[list[bytes]] = []
        self.ops: list[bytes] = []
        self.y = TOP
        self._new_page()

    # -- primitives
    def _new_page(self) -> None:
        if self.ops:
            self.pages.append(self.ops)
        self.ops = []
        self.y = TOP

    def page_break(self) -> None:
        self._new_page()

    def ensure(self, height: float) -> None:
        if self.y - height < BOTTOM:
            self.page_break()

    def text(self, x: float, y: float, s: str, font: str, size: float,
             color: tuple[float, float, float] = (0.1, 0.11, 0.14)) -> None:
        self.ops.append(
            b"BT /%s %.2f Tf %.3f %.3f %.3f rg %.2f %.2f Td (" % (
                font.encode(), size, color[0], color[1], color[2], x, y)
            + _escape(s) + b") Tj ET\n"
        )

    def line(self, x1: float, y1: float, x2: float, y2: float,
             width: float = 0.5, gray: float = 0.78) -> None:
        self.ops.append(
            b"%.3f G %.2f w %.2f %.2f m %.2f %.2f l S\n" % (gray, width, x1, y1, x2, y2)
        )

    def rect(self, x: float, y: float, w: float, h: float,
             color: tuple[float, float, float]) -> None:
        self.ops.append(
            b"%.3f %.3f %.3f rg %.2f %.2f %.2f %.2f re f\n" % (*color, x, y, w, h)
        )

    # -- blocks
    def paragraph(self, text: str, font: str = "F1", size: float = 9.5,
                  leading: float = 13.0, color=(0.1, 0.11, 0.14),
                  indent: float = 0.0, bullet: str = "") -> None:
        lines = wrap(text, font, size, CONTENT_W - indent)
        self.ensure(leading * min(len(lines), 3))
        for idx, line in enumerate(lines):
            if self.y - leading < BOTTOM:
                self.page_break()
            if idx == 0 and bullet:
                self.text(MARGIN + indent - 9, self.y, bullet, font, size, color)
            self.text(MARGIN + indent, self.y, line, font, size, color)
            self.y -= leading
        self.y -= 3

    def heading(self, text: str, level: int) -> None:
        size = {1: 14.5, 2: 11.5, 3: 9.8}[level]
        color = {1: (0.12, 0.31, 0.47), 2: (0.1, 0.11, 0.14), 3: (0.36, 0.39, 0.45)}[level]
        self.ensure(size * 3)
        self.y -= 8 if level > 1 else 12
        self.paragraph(text, "F2", size, size + 3.5, color)
        if level == 1:
            self.line(MARGIN, self.y + 6, MARGIN + CONTENT_W, self.y + 6, 0.7, 0.72)
            self.y -= 4

    def table(self, headers: list[str], rows: list[list[str]]) -> None:
        cols = len(headers)
        if not cols:
            return
        size, pad, leading = 7.4, 4.0, 9.2
        natural = []
        for c in range(cols):
            body = [r[c] if c < len(r) else "" for r in rows]
            # Headers are set in bold, so they must be measured in bold.
            widest = max(
                [text_width(headers[c], "F2", size)]
                + [text_width(x, "F1", size) for x in body]
            )
            natural.append(widest + 2 * pad)
        widths = _column_widths(natural)
        has_header = any(h.strip() for h in headers)

        def draw_row(cells: list[str], font: str, header: bool) -> None:
            wrapped = [
                wrap(cells[c] if c < len(cells) else "", font, size, widths[c] - 2 * pad)
                for c in range(cols)
            ]
            height = max(len(w) for w in wrapped) * leading + 2 * pad
            if self.y - height < BOTTOM:
                self.page_break()
                if has_header:
                    draw_row(headers, "F2", True)
            top = self.y
            if header:
                self.rect(MARGIN, top - height + 2, CONTENT_W, height, (0.12, 0.31, 0.47))
            x = MARGIN
            for c in range(cols):
                ty = top - pad - size + 1
                for line in wrapped[c]:
                    self.text(x + pad, ty, line, font, size,
                              (1, 1, 1) if header else (0.1, 0.11, 0.14))
                    ty -= leading
                x += widths[c]
            self.y = top - height
            self.line(MARGIN, self.y + 2, MARGIN + CONTENT_W, self.y + 2, 0.4, 0.82)

        self.ensure(40)
        if has_header:
            draw_row(headers, "F2", True)
        for row in rows:
            draw_row(row, "F1", False)
        self.y -= 8

    # -- serialization
    def save(self, path: Path) -> None:
        if self.ops:
            self.pages.append(self.ops)
        total = len(self.pages)
        objects: list[bytes] = []

        def add(body: bytes) -> int:
            objects.append(body)
            return len(objects)

        font_ids = {}
        for key, name in _FONT_NAMES.items():
            font_ids[key] = add(
                b"<< /Type /Font /Subtype /Type1 /BaseFont /%s /Encoding /WinAnsiEncoding >>"
                % name.encode()
            )
        pages_id = add(b"")  # placeholder, filled after page objects exist
        page_ids = []
        for index, ops in enumerate(self.pages, start=1):
            stream = b"".join(ops)
            stream += self._furniture(index, total)
            compressed = zlib.compress(stream)
            content_id = add(
                b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(compressed)
                + compressed + b"\nendstream"
            )
            resources = b" ".join(
                b"/%s %d 0 R" % (k.encode(), v) for k, v in font_ids.items()
            )
            page_ids.append(add(
                b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %.0f %.0f ] "
                b"/Resources << /Font << %s >> >> /Contents %d 0 R >>"
                % (pages_id, PAGE_W, PAGE_H, resources, content_id)
            ))
        objects[pages_id - 1] = (
            b"<< /Type /Pages /Count %d /Kids [%s] >>"
            % (total, b" ".join(b"%d 0 R" % pid for pid in page_ids))
        )
        info_id = add(
            b"<< /Title (%s) /Producer (version-scoper) >>" % _escape(self.title)
        )
        catalog_id = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)

        out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for num, body in enumerate(objects, start=1):
            offsets.append(len(out))
            out += b"%d 0 obj\n" % num + body + b"\nendobj\n"
        xref_at = len(out)
        out += b"xref\n0 %d\n" % (len(objects) + 1)
        out += b"0000000000 65535 f \n"
        for off in offsets[1:]:
            out += b"%010d 00000 n \n" % off
        out += (
            b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
            % (len(objects) + 1, catalog_id, info_id, xref_at)
        )
        path.write_bytes(bytes(out))

    def _furniture(self, page: int, total: int) -> bytes:
        ops: list[bytes] = []
        head = _escape(self.title)
        ops.append(
            b"BT /F1 7.50 Tf 0.36 0.39 0.45 rg %.2f %.2f Td (" % (MARGIN, PAGE_H - 44)
            + head + b") Tj ET\n"
        )
        footer = _escape(f"{self.footer}  |  Page {page} of {total}")
        ops.append(
            b"BT /F1 7.50 Tf 0.36 0.39 0.45 rg %.2f %.2f Td (" % (MARGIN, 44)
            + footer + b") Tj ET\n"
        )
        ops.append(
            b"0.780 G 0.5 w %.2f %.2f m %.2f %.2f l S\n"
            % (MARGIN, PAGE_H - 52, MARGIN + CONTENT_W, PAGE_H - 52)
        )
        ops.append(
            b"0.780 G 0.5 w %.2f %.2f m %.2f %.2f l S\n"
            % (MARGIN, 56, MARGIN + CONTENT_W, 56)
        )
        return b"".join(ops)


def render(roadmap: Roadmap, path: str | Path) -> Path:
    """Render the roadmap to a PDF without any third-party dependency."""
    from .render_markdown import render as render_md

    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    title = f"{roadmap.product.name} — Product Versioning Map"
    writer = _Writer(title, f"Generated by version-scoper v{roadmap.tool_version}")

    for block in parse_markdown(render_md(roadmap)):
        kind = block[0]
        if kind == "h1":
            writer.heading(block[1], 1)
        elif kind == "h2":
            writer.heading(block[1], 2)
        elif kind == "h3":
            writer.heading(block[1], 3)
        elif kind == "p":
            writer.paragraph(block[1])
        elif kind == "bullet":
            writer.paragraph(block[1], indent=14, bullet="-")
        elif kind == "note":
            writer.paragraph(block[1], "F3", 8.6, 11.5, (0.36, 0.39, 0.45))
        elif kind == "code":
            for line in block[1]:
                writer.paragraph(line or " ", "F1", 8.2, 11.0, (0.25, 0.27, 0.32), indent=10)
        elif kind == "table":
            writer.table(block[1], block[2])

    writer.save(path)
    return path
