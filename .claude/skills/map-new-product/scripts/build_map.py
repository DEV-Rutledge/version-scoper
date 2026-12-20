#!/usr/bin/env python3
"""Entry point for the map-new-product skill.

Wraps the bundled scoping engine so the skill can be invoked with one command
from any working directory, with no install step:

    python3 <skill>/scripts/build_map.py build spec.yaml -o .
    python3 <skill>/scripts/build_map.py validate spec.yaml
    python3 <skill>/scripts/build_map.py init -o spec.yaml

The engine lives beside this file, so copying the whole skill directory
anywhere keeps it working. PyYAML is the only hard requirement; ReportLab is
optional and only changes how the PDF looks, never whether one is produced.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

try:
    from version_scoper.cli import main
except ImportError as exc:  # pragma: no cover - only hit on a broken checkout
    if "yaml" in str(exc).lower():
        sys.exit(
            "version-scoper needs PyYAML to read spec files.\n"
            "  pip install pyyaml"
        )
    raise

if __name__ == "__main__":
    raise SystemExit(main())
