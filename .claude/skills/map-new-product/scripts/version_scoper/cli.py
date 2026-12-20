"""Command-line interface for version-scoper."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, spec as spec_mod
from .builder import DEFAULT_FORMATS, build_map
from .interview import InterviewAborted
from .interview import run as run_interview
from .narrative import fmt_caps
from .planner import PlanError
from .spec import SpecError

DATA = Path(__file__).parent / "data"


def _bold(text: str) -> str:
    return f"\033[1m{text}\033[0m" if sys.stdout.isatty() else text


def _dim(text: str) -> str:
    return f"\033[2m{text}\033[0m" if sys.stdout.isatty() else text


def _formats(raw: str) -> tuple[str, ...]:
    if raw.strip().lower() == "all":
        return DEFAULT_FORMATS
    chosen = tuple(f.strip().lower() for f in raw.split(",") if f.strip())
    unknown = [f for f in chosen if f not in DEFAULT_FORMATS]
    if unknown:
        raise argparse.ArgumentTypeError(
            f"unknown format(s) {unknown}; choose from {list(DEFAULT_FORMATS)} or 'all'"
        )
    return chosen or DEFAULT_FORMATS


def _report(result) -> None:
    roadmap = result.roadmap
    print()
    print(_bold(f"{result.product.name} — versioning map built"))
    print(_dim(f"  {result.product.goal}"))
    print()
    width = max((len(r.name) for r in roadmap.releases), default=10)
    for plan in roadmap.releases:
        bar_len = 22
        filled = min(int(round(bar_len * plan.utilization / 100.0)), bar_len)
        bar = "█" * filled + "·" * (bar_len - filled)
        print(
            f"  {plan.label:<6} {plan.name:<{width}}  {bar} "
            f"{plan.committed:>5.1f}/{plan.capacity:<5.1f} pw  "
            f"{fmt_caps(len(plan.capability_ids)):>7}"
        )
    if roadmap.beyond_horizon:
        n = len(roadmap.beyond_horizon)
        noun = "capability" if n == 1 else "capabilities"
        print(_dim(f"  {'':<6} {n} {noun} beyond the horizon"))
    print()
    print(_bold("  Files"))
    for path in result.files:
        print(f"    {path}")
    if result.pdf_engine == "built-in":
        print(_dim("    (PDF written with the built-in engine; "
                   "`pip install reportlab` for the designed layout)"))
    if roadmap.warnings:
        n = len(roadmap.warnings)
        print()
        print(_bold(f"  {n} planning advisor{'y' if n == 1 else 'ies'}"))
        for warning in roadmap.warnings:
            print(f"    ! {warning}")
    print()


# --- commands ---------------------------------------------------------------


def cmd_init(args) -> int:
    dest = Path(args.output)
    if dest.exists() and not args.force:
        print(f"error: {dest} already exists (use --force to overwrite)", file=sys.stderr)
        return 1
    dest.write_text((DATA / "starter.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Wrote starter spec to {dest}")
    print(_dim(f"Edit it, then run: version-scoper build {dest}"))
    return 0


def cmd_validate(args) -> int:
    product = spec_mod.load(args.spec)
    from .planner import plan_roadmap

    roadmap = plan_roadmap(product)
    print(f"{args.spec}: valid — {len(product.capabilities)} capabilities, "
          f"{len(roadmap.releases)} releases planned")
    for warning in roadmap.warnings:
        print(f"  ! {warning}")
    return 0


def cmd_build(args) -> int:
    product = spec_mod.load(args.spec)
    result = build_map(
        product, outdir=args.outdir, formats=args.formats, folder_name=args.folder,
    )
    _report(result)
    return 0


def cmd_demo(args) -> int:
    product = spec_mod.load(DATA / "demo.yaml")
    result = build_map(product, outdir=args.outdir, formats=args.formats)
    _report(result)
    return 0


def cmd_interview(args) -> int:
    try:
        product = run_interview()
    except InterviewAborted as exc:
        print(f"\n{exc}", file=sys.stderr)
        return 130

    # Round-trip through the validator so the interview cannot produce a spec
    # the build step would reject.
    try:
        product = spec_mod.parse(spec_mod.to_dict(product))
    except SpecError as exc:
        print(f"\nThe answers did not form a valid spec: {exc}", file=sys.stderr)
        return 2

    spec_path = Path(args.spec_out) if args.spec_out else Path(f"{product.slug}-spec.yaml")
    spec_path.write_text(spec_mod.dump_yaml(product), encoding="utf-8")
    print(f"\nSpec saved to {spec_path}")

    if args.no_build:
        print(_dim(f"Run: version-scoper build {spec_path}"))
        return 0
    result = build_map(product, outdir=args.outdir, formats=args.formats)
    _report(result)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="version-scoper",
        description=(
            "Build a software product versioning map — scored, dependency-aware and "
            "capacity-bounded — as Markdown and PDF."
        ),
        epilog="Start with: version-scoper interview   (or: version-scoper demo)",
    )
    parser.add_argument("--version", action="version", version=f"version-scoper {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_output_args(p, with_folder=False):
        p.add_argument(
            "-o", "--outdir", default=".",
            help="parent directory for the product folder (default: current directory)",
        )
        p.add_argument(
            "-f", "--formats", type=_formats, default=DEFAULT_FORMATS,
            help="comma-separated: md,pdf,json,spec (default: all)",
        )
        if with_folder:
            p.add_argument(
                "--folder", default=None,
                help="override the output folder name (default: the product name)",
            )

    p_interview = sub.add_parser(
        "interview", help="answer questions, then generate the documents"
    )
    p_interview.add_argument("--spec-out", default=None, help="where to save the spec file")
    p_interview.add_argument(
        "--no-build", action="store_true", help="save the spec but do not generate documents"
    )
    add_output_args(p_interview)
    p_interview.set_defaults(func=cmd_interview)

    p_build = sub.add_parser("build", help="generate documents from an existing spec file")
    p_build.add_argument("spec", help="path to a .yaml or .json product spec")
    add_output_args(p_build, with_folder=True)
    p_build.set_defaults(func=cmd_build)

    p_init = sub.add_parser("init", help="write a commented starter spec to edit by hand")
    p_init.add_argument("-o", "--output", default="product-spec.yaml")
    p_init.add_argument("--force", action="store_true", help="overwrite an existing file")
    p_init.set_defaults(func=cmd_init)

    p_validate = sub.add_parser("validate", help="check a spec and print planning advisories")
    p_validate.add_argument("spec")
    p_validate.set_defaults(func=cmd_validate)

    p_demo = sub.add_parser("demo", help="build the bundled example product end to end")
    add_output_args(p_demo)
    p_demo.set_defaults(func=cmd_demo)

    return parser


def _utf8_console() -> None:
    """The summary uses bar characters. A Windows console in a legacy code page
    can't encode them and would crash the run after the files were written."""
    for stream in (sys.stdout, sys.stderr):
        try:
            if (stream.encoding or "").lower().replace("-", "") != "utf8":
                stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv: list[str] | None = None) -> int:
    _utf8_console()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except (SpecError, PlanError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\ncancelled", file=sys.stderr)
        return 130


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
