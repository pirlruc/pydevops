"""Parse the log files that the ci-scripts job leaves in ``_ci_summary/``."""

from __future__ import annotations

import re


def _pytest_int_after(line: str, pattern: str) -> int:
    """First capturing group from ``pattern`` on ``line``, parsed as int, else ``0``."""
    m = re.search(pattern, line)
    return int(m.group(1)) if m else 0


def _passed_failed_from_summary_line(line: str) -> tuple[int, int] | None:
    """Parse one pytest summary line into ``(passed, failed)``; ``failed`` includes errors."""
    line = line.strip()
    if not re.search(r'\b\d+\s+(passed|failed|error)', line):
        return None

    passed_n = _pytest_int_after(line, r'(\d+)\s+passed')
    failed_n = _pytest_int_after(line, r'(\d+)\s+failed')
    err_n = _pytest_int_after(line, r'(\d+)\s+errors?')
    if passed_n == 0 and failed_n == 0 and err_n == 0:
        return None

    return passed_n, failed_n + err_n


def _pytest_successful_failed(text: str) -> tuple[int, int] | None:
    """From pytest's last summary line, return ``(passed_count, failed_count)``."""
    for line in reversed(text.strip().splitlines()):
        got = _passed_failed_from_summary_line(line)
        if got is not None:
            return got

    return None


def _pytest_coverage_pct(text: str) -> str:
    """Return ``TOTAL`` line coverage percentage like ``95``, or empty if not found."""
    m = re.search(r'^TOTAL\s+.*\s+(\d+)\s*%', text, re.MULTILINE)
    return m.group(1) if m else ''


def _pylint_rating_value(text: str) -> str:
    """Return pylint ``X.XX`` rating substring, or empty if not found."""
    m = re.search(r'rated at\s+([\d.]+)/10', text, re.IGNORECASE)
    return m.group(1) if m else ''


def _interrogate_actual_pct(text: str) -> str:
    """Return docstring coverage percentage text (e.g. ``100.0%``), or empty."""
    for pat in (
        r'actual:\s*([\d.]+%)',
        r'Passed:\s*([\d.]+%)',
        r'([\d.]+%)\s*interrogate',
        r'INTERROGATE.*?([\d.]+%)',
    ):
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1)

    return ''


def _radon_cc_raw_line(text: str) -> str:
    """Return the line containing ``Overall max CC``, or empty string."""
    for line in text.splitlines():
        if 'Overall max CC' in line:
            return line.strip()

    return ''


def _radon_mi_raw_line(text: str) -> str:
    """Return the line containing ``Minimum MI``, or empty string."""
    for line in text.splitlines():
        if 'Minimum MI' in line:
            return line.strip()

    return ''


def _pip_audit_summary(text: str) -> tuple[int, int, int, int, int, int] | None:
    """Parse ``PIP-AUDIT SUMMARY`` line into counts."""
    m = re.search(
        r'PIP-AUDIT SUMMARY:\s*total=(\d+)\s+low=(\d+)\s+medium=(\d+)\s+high=(\d+)'
        r'\s+critical=(\d+)\s+unknown=(\d+)',
        text,
    )
    if not m:
        return None
    return (
        int(m.group(1)),
        int(m.group(2)),
        int(m.group(3)),
        int(m.group(4)),
        int(m.group(5)),
        int(m.group(6)),
    )
