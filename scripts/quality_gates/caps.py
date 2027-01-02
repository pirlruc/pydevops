"""Caller profile values looser than the org ones need a deviation (PY-RUN-006, PY-SEC-004).

Coverage, complexity, maintainability and docstring floors, and the type,
Any-density and vulnerability caps, follow the one rule of ``deviation_records``.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from scripts.deviation_records import caller_deviations, looser_values
from scripts.org_thresholds import ThresholdError, parse_threshold_yaml

CAP_KEYS: tuple[str, ...] = (
    'type_coverage_min',
    'imprecision_lt_percent',
    'any_exprs_per_kloc_lt',
    'vuln_high_max',
)


def require_recorded(values: Mapping[str, float], org: Mapping[str, float]) -> None:
    """Raise when a value is looser than the org one and no deviation records it.

    Args:
        values: Values of the caller by profile key.
        org: The org floors, with those keys.

    Raises:
        ThresholdError: A value is looser than the org one without a record.
    """
    found = looser_values(values, org, caller_deviations())
    if found:
        raise ThresholdError('; '.join(found))


def caller_caps(path: Path, org: dict[str, float]) -> dict[str, float]:
    """Return the caps that the caller profile sets; a key it lacks keeps the tier value.

    Args:
        path: The caller profile.
        org: The org floors, with every cap key.

    Returns:
        Value by profile key.

    Raises:
        ThresholdError: A value is looser than the org one without a record.
    """
    parsed = parse_threshold_yaml(path.read_text(encoding='utf-8'))
    found = {key: parsed[key] for key in CAP_KEYS if key in parsed}
    require_recorded(found, org)
    return found
