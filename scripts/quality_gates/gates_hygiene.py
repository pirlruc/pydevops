"""Hygiene gates: vulture and deptry (PY-QUAL-003), and the Hypothesis CI profile (PY-TEST-004).

They run when the caller sets ``vulture_deptry_gate`` (``VULTURE_DEPTRY_GATE``).
A missing report or a tool error fails closed.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from scripts.quality_gates.jsonutil import read_json

RowList = list[dict[str, object]]

# vulture prints one finding per line: ``path:line: <message> (NN% confidence)``.
_VULTURE_LINE = re.compile(r'^.+:\d+: .+ \(\d+% confidence')
# 0 is no dead code and 3 is dead code found. 1 and 2 are input or usage errors.
_VULTURE_EXIT_OK = {'0': False, '3': True}


def hygiene_gate_enabled() -> bool:
    """True when the caller turned on the vulture and deptry gate."""
    return os.environ.get('VULTURE_DEPTRY_GATE', '').strip().lower() in {'1', 'true', 'yes'}


def deptry_violation_count(root: Path) -> int | None:
    """Return the number of deptry violations, or ``None`` when the JSON report is unusable."""
    data = read_json(root / 'deptry.json')
    if not isinstance(data, list):
        return None
    return len(data)


def vulture_finding_count(root: Path) -> int | None:
    """Return the number of vulture findings, or ``None`` when the run failed.

    The exit code must agree with the report: 3 with findings, 0 without.
    """
    found = _vulture_exit_found(root / 'vulture.exit')
    count = _vulture_report_count(root / 'vulture.txt')
    if found is None or count is None or (count > 0) != found:
        return None
    return count


def _vulture_exit_found(status: Path) -> bool | None:
    """Map the saved vulture exit code to "found dead code", or ``None`` when it is unusable."""
    if not status.is_file():
        return None
    return _VULTURE_EXIT_OK.get(status.read_text(encoding='utf-8').strip())


def _vulture_report_count(report: Path) -> int | None:
    """Count the finding lines of the vulture report, or ``None`` when it is missing."""
    if not report.is_file():
        return None
    lines = report.read_text(encoding='utf-8').splitlines()
    return sum(1 for line in lines if _VULTURE_LINE.match(line))


def _row(gate: str, count: int | None, what: str) -> tuple[dict[str, object], list[str]]:
    """Build one row: zero findings pass, an unusable report fails closed."""
    if count is None:
        row = {
            'gate': gate,
            'actual': f'missing or invalid {what} report',
            'required': '0',
            'ok': False,
        }
        return row, [f'{what} report']
    ok = count == 0
    return {'gate': gate, 'actual': str(count), 'required': '0', 'ok': ok}, [] if ok else [
        f'{what} findings'
    ]


def gate_vulture_deptry(root: Path) -> tuple[RowList, list[str]]:
    """Evaluate deptry and vulture when the gate is on; otherwise add nothing."""
    if not hygiene_gate_enabled():
        return [], []

    deptry_row, deptry_fail = _row('deptry (dependencies)', deptry_violation_count(root), 'deptry')
    vulture_row, vulture_fail = _row('vulture (dead code)', vulture_finding_count(root), 'vulture')
    return [deptry_row, vulture_row], deptry_fail + vulture_fail


def _hypothesis_result(root: Path) -> str:
    """Return the result line of the check, or the last line of its errors when it has none."""
    report = root / 'hypothesis_profile.txt'
    lines = report.read_text(encoding='utf-8').splitlines() if report.is_file() else []
    if lines:
        return lines[0]
    errors = root / 'hypothesis_profile.stderr'
    reason = (
        errors.read_text(encoding='utf-8', errors='replace').split('\n') if errors.is_file() else []
    )
    last = [line for line in reason if line.strip()][-1:]
    return last[0] if last else 'missing hypothesis_profile.txt'


def gate_hypothesis_profile(root: Path) -> tuple[RowList, list[str]]:
    """Pass only when the caller's Hypothesis profile is registered and derandomized (PY-TEST-004).

    ``hypothesis_profile_check.py`` writes ``hypothesis_profile.txt``. No profile
    input adds no row.
    """
    profile = os.environ.get('HYPOTHESIS_PROFILE', '').strip()
    if not profile:
        return [], []

    result = _hypothesis_result(root)
    ok = result.startswith('ok:')
    row = {
        'gate': f'Hypothesis profile ({profile})',
        'actual': result,
        'required': 'derandomize=True',
        'ok': ok,
    }
    return [row], [] if ok else ['hypothesis profile']
