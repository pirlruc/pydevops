"""Type, Any-density and vulnerability caps of the caller profile (PY-RUN-006, PY-SEC-004).

A caller value looser than the org profile applies only when a deviation of the
caller records it (``deviation_records``).
"""

from __future__ import annotations

from pathlib import Path

from scripts.deviation_records import caller_deviations, recorded_numbers
from scripts.org_thresholds import ThresholdError, parse_threshold_yaml

# Profile key: whether a higher value is the looser one.
CAP_KEYS: dict[str, bool] = {
    'type_coverage_min': False,
    'imprecision_lt_percent': True,
    'any_exprs_per_kloc_lt': True,
    'vuln_high_max': True,
}


def _looser(value: float, than: float, higher_is_looser: bool) -> bool:
    """Whether ``value`` allows more than ``than``."""
    return value > than if higher_is_looser else value < than


def _check(key: str, value: float, org: float) -> None:
    """Raise when ``value`` is looser than the org value and no deviation records it."""
    higher = CAP_KEYS[key]
    if not _looser(value, org, higher):
        return
    records = recorded_numbers(caller_deviations(), key)
    if all(_looser(value, record, higher) for record in records):
        raise ThresholdError(
            f'{key} {value:g} is looser than the org value {org:g}, and no approved, unexpired '
            f'entry of docs/guardrail-deviations.yml with key {key} records it'
        )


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
    for key, value in found.items():
        _check(key, value, org[key])
    return found
