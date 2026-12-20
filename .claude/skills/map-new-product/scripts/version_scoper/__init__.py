"""version-scoper — build a software product versioning map from a product spec.

Public entry points::

    from version_scoper import build_map, load_spec

    product = load_spec("my-product.yaml")
    result = build_map(product, outdir=".")
    print(result.folder, result.files)
"""

from __future__ import annotations

__version__ = "1.0.0"

from .builder import BuildResult, build_map  # noqa: E402
from .planner import PlanError, plan_roadmap  # noqa: E402
from .spec import SpecError, load as load_spec, parse as parse_spec  # noqa: E402

__all__ = [
    "__version__",
    "BuildResult",
    "PlanError",
    "SpecError",
    "build_map",
    "load_spec",
    "parse_spec",
    "plan_roadmap",
]
