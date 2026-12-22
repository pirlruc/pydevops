"""Parse mypy any-exprs report artifacts."""

from __future__ import annotations

import re
from pathlib import Path

from scripts.quality_gates.jsonutil import parse_float_or_none

_RE_ANY_EXPRS_TOTAL = re.compile(r'^\s*Total\s+(\d+)\s+(\d+)\s+([\d.]+)%\s*$', re.I)
_RE_ANY_EXPRS_ROW = re.compile(r'^\s*(\S+)\s+(\d+)\s+(\d+)\s+([\d.]+)%\s*$')


def _read_report_lines(path: Path) -> list[str]:
    """Return report lines, or an empty list when file is missing."""
    if not path.is_file():
        return []
    return path.read_text(encoding='utf-8', errors='replace').splitlines()


def _totals_from_total_line(lines: list[str]) -> tuple[int, int, float] | None:
    """Parse the trailing Total row when present."""
    for raw in reversed(lines):
        if m := _RE_ANY_EXPRS_TOTAL.match(raw.strip()):
            cov = parse_float_or_none(m.group(3))
            return None if cov is None else (int(m.group(1)), int(m.group(2)), cov)
    return None


def _row_pair(line: str) -> tuple[int, int] | None:
    """Parse one any-exprs data row into (any_count, expr_count); noise gives None."""
    stripped = line.strip()
    if not stripped or stripped.startswith('-') or stripped.lower().startswith('name '):
        return None
    m = _RE_ANY_EXPRS_ROW.match(stripped)
    if not m or m.group(1).lower() == 'total':
        return None
    return int(m.group(2)), int(m.group(3))


def _totals_from_rows(lines: list[str]) -> tuple[int, int, float] | None:
    """Aggregate rows and recompute coverage when Total row is absent."""
    pairs = [pair for raw in lines if (pair := _row_pair(raw)) is not None]
    anys = sum(a for a, _ in pairs)
    exprs = sum(e for _, e in pairs)
    if not pairs or exprs <= 0:
        return None
    return anys, exprs, 100.0 * float(exprs - anys) / float(exprs)


def mypy_any_exprs_totals(root: Path) -> tuple[int, int, float] | None:
    """Return (anys, exprs, coverage_pct) from any-exprs report, or None."""
    lines = _read_report_lines(root / 'mypy-reports' / 'anyexprs' / 'any-exprs.txt')
    if not lines:
        return None
    from_total = _totals_from_total_line(lines)
    if from_total is not None:
        return from_total
    return _totals_from_rows(lines)


def mypy_any_exprs_report_usable(root: Path) -> int | None:
    """Return 0 when any-exprs report is parseable (High-tier substance check)."""
    return 0 if mypy_any_exprs_totals(root) is not None else None
