"""Formatter gate: ``ruff format --check`` must find nothing to reformat (PY-QUAL-001, PY-RUN-002).

The report is ``ruff_format.txt`` and the saved exit code is ``ruff_format.exit``.
Ruff exits 0 when every file is formatted, 1 when it would reformat a file, and 2 on an error.
A missing file or an unusable exit code fails closed at every strictness level.
"""

from __future__ import annotations

from pathlib import Path

RowList = list[dict[str, object]]

_WOULD_REFORMAT = 'Would reformat: '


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
    lines = report.read_text(encoding='utf-8').splitlines()
    return [line[len(_WOULD_REFORMAT):].strip() for line in lines if line.startswith(_WOULD_REFORMAT)]


def gate_ruff_format(root: Path) -> tuple[RowList, list[str]]:
    """Fail when ruff would reformat any file, or when the check did not run."""
    gate = 'ruff format --check'
    code = format_exit_code(root)
    if code is None or code not in {0, 1}:
        row = {'gate': gate, 'actual': 'missing or invalid ruff format report', 'required': '0 files', 'ok': False}
        return [row], ['ruff format report']
    files = files_to_reformat(root)
    if code == 0 and not files:
        return [{'gate': gate, 'actual': '0 files', 'required': '0 files', 'ok': True}], []
    names = ', '.join(files) if files else 'see ruff_format.txt'
    row = {'gate': gate, 'actual': f'{len(files)} files would be reformatted: {names}', 'required': '0 files', 'ok': False}
    return [row], ['ruff format']
