"""Orchestration: spec in, document folder out."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from . import export, render_markdown, render_pdf, spec as spec_mod
from .models import Product, Roadmap
from .planner import plan_roadmap

DEFAULT_FORMATS = ("md", "pdf", "json", "spec")


def safe_folder_name(name: str) -> str:
    """A folder named after the product, readable but safe on every platform."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "-", str(name)).strip(" .")
    cleaned = re.sub(r"\s+", " ", cleaned)[:100].strip(" .")
    if not cleaned:
        return "product"
    # Windows refuses these names (with or without an extension), e.g. a product called "Con".
    if re.fullmatch(r"(con|prn|aux|nul|com[0-9]|lpt[0-9])(\..*)?", cleaned, re.IGNORECASE):
        cleaned = f"{cleaned} (product)"
    return cleaned


@dataclass
class BuildResult:
    product: Product
    roadmap: Roadmap
    folder: Path
    files: list[Path] = field(default_factory=list)
    pdf_engine: str = ""


def build_map(
    product: Product,
    outdir: str | Path = ".",
    formats: tuple[str, ...] | list[str] = DEFAULT_FORMATS,
    folder_name: str | None = None,
) -> BuildResult:
    """Plan the roadmap and write the requested artifacts.

    Documents land in ``<outdir>/<Product Name>/``. Existing files with the same
    names are overwritten — the documents are derived, and the spec is the source
    of truth.
    """
    roadmap = plan_roadmap(product)
    roadmap.generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    from . import __version__

    roadmap.tool_version = __version__

    folder = Path(outdir) / (folder_name or safe_folder_name(product.name))
    folder.mkdir(parents=True, exist_ok=True)
    slug = product.slug
    result = BuildResult(product=product, roadmap=roadmap, folder=folder)

    if "md" in formats:
        path = folder / f"{slug}-versioning-map.md"
        path.write_text(render_markdown.render(roadmap), encoding="utf-8")
        result.files.append(path)

    if "pdf" in formats:
        path = folder / f"{slug}-versioning-map.pdf"
        render_pdf.render(roadmap, path)
        result.files.append(path)
        result.pdf_engine = "reportlab" if render_pdf.HAVE_REPORTLAB else "built-in"

    if "json" in formats:
        path = folder / f"{slug}-roadmap.json"
        path.write_text(export.to_json(roadmap), encoding="utf-8")
        result.files.append(path)

    if "spec" in formats:
        path = folder / f"{slug}-spec.yaml"
        path.write_text(spec_mod.dump_yaml(product), encoding="utf-8")
        result.files.append(path)

    return result
