#!/usr/bin/env python3
"""Thin entrypoint for the scorecard summary: ``python3 scripts/scorecard_summary.py ...``."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

# Direct execution puts ``scripts/`` on the path, not the repository root.
_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

main = importlib.import_module('scripts.scorecard_cli').main

__all__ = ['main']


if __name__ == '__main__':
    raise SystemExit(main())
