"""Formatter gate: ``ruff format --check`` must find nothing to reformat (PY-QUAL-001, PY-RUN-002).

The report is ``ruff_format.txt`` and the saved exit code is ``ruff_format.exit``.
Ruff exits 0 when every file is formatted, 1 when it would reformat a file, and 2 on an error.
A missing file or an unusable exit code fails closed at every strictness level.
"""

from __future__ import annotations

import re
from pathlib import Path

RowList = list[dict[str, object]]

# Ruff prints either ``Would reformat: <path>`` or, from 0.16 with diff output,
# an ``unformatted: File would be reformatted`` diagnostic whose location line is
# `` --> <path>:<line>:<col>``. Both name one file per finding.
_WOULD_REFORMAT = re.compile(r'^Would reformat: (?P<path>.+)$')
_DIAGNOSTIC_LOCATION = re.compile(r'^\s*--> (?P<path>.+?):\d+:\d+$')


def format_exit_code(root: Path) -> int | None:
    """Return the saved ``ruff format --check`` exit code, or ``None`` when unusable."""
    status = root / 'ruff_format.exit'
    if not status.is_file() or not (root / 'ruff_format.txt').is_file():
        return None
    raw = status.read_text(encoding='utf-8').strip()
    return int(raw) if raw.isdigit() else None


def files_to_reformat(root: Path) -> list[str]:
    """Return the paths ruff would reformat, read from ``ruff_format.txt``."""
    report = root / 'ruff_format.txt'
    if not report.is_file():
        return []
    found: list[str] = []
    for line in report.read_text(encoding='utf-8').splitlines():
        match = _WOULD_REFORMAT.match(line) or _DIAGNOSTIC_LOCATION.match(line)
        if match and match.group('path').strip() not in found:
            found.append(match.group('path').strip())
    return found


def _row(ok: bool, actual: str) -> RowList:
    """Build the single gate row."""
    return [{'gate': 'ruff format --check', 'actual': actual, 'required': '0 files', 'ok': ok}]


def gate_ruff_format(root: Path) -> tuple[RowList, list[str]]:
    """Fail when ruff would reformat any file, or when the check did not run."""
    code = format_exit_code(root)
    if code not in {0, 1}:
        return _row(False, 'missing or invalid ruff format report'), ['ruff format report']
    files = files_to_reformat(root)
    if code == 0 and not files:
        return _row(True, '0 files'), []
    names = ', '.join(files) or 'see ruff_format.txt'
    return _row(False, f'{len(files)} files would be reformatted: {names}'), ['ruff format']
