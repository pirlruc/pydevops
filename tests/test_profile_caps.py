"""Type, Any-density and vulnerability caps come from the profile (PDO-AUDIT22-001-T17)."""

from __future__ import annotations

from pathlib import Path

import pytest

from scripts import org_thresholds
from scripts.org_thresholds import ThresholdError
from scripts.quality_gates import config

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / 'scripts' / 'python.profile.thresholds.yml'
CAPS = {
    'type_coverage_min': 'mypy_type_coverage_min',
    'imprecision_lt_percent': 'mypy_imprecision_lt_pct',
    'any_exprs_per_kloc_lt': 'mypy_any_per_kloc_lt',
    'vuln_high_max': 'vuln_high_max',
}
LOOSER = {
    'type_coverage_min': 90.0,
    'imprecision_lt_percent': 40.0,
    'any_exprs_per_kloc_lt': 5.0,
    'vuln_high_max': 2.0,
}
STRICTER = {
    'type_coverage_min': 99.0,
    'imprecision_lt_percent': 10.0,
    'any_exprs_per_kloc_lt': 0.5,
    'vuln_high_max': 0.0,
}


def profile(folder: Path, changes: dict[str, float], drop: tuple[str, ...] = ()) -> Path:
    """Write the org profile with changed or dropped keys."""
    lines = [
        line
        for line in PROFILE.read_text(encoding='utf-8').splitlines()
        if line.split(':', 1)[0] not in (*changes, *drop)
    ]
    lines += [f'{key}: {value}' for key, value in changes.items()]
    path = folder / 'profile.thresholds.yml'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')
    return path


def record(folder: Path, key: str, value: float) -> Path:
    """Write a deviation for one key."""
    path = folder / 'guardrail-deviations.yml'
    path.write_text(
        f'deviations:\n  - id: PY-RUN-006\n    key: {key}\n    org_default: 0\n'
        f'    repo_value: {value}\n    approved_by: Engineering Lead\n    review: 2999-01-01\n',
        encoding='utf-8',
    )
    return path


@pytest.mark.parametrize('key', CAPS)
def test_the_built_in_default_equals_the_profile(key: str) -> None:
    """A caller without a profile gets the org value (CI-022, GR-SHAREDFLOOR-001)."""
    parsed = org_thresholds.parse_threshold_yaml(PROFILE.read_text(encoding='utf-8'))
    assert org_thresholds.default_python_floors()[key] == parsed[key]


@pytest.mark.parametrize('key', CAPS)
def test_the_high_tier_reads_the_pinned_profile(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A profile with another value changes the tier."""
    org = org_thresholds.load_python_floors(ROOT) | {key: STRICTER[key] + 1}
    monkeypatch.setattr(config, 'load_org_python_floors', lambda: org)
    assert getattr(config._build_strictness()['High'], CAPS[key]) == STRICTER[key] + 1


@pytest.mark.parametrize('key', CAPS)
def test_a_looser_caller_value_needs_a_record(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a deviation the gates stop and name the key."""
    monkeypatch.delenv('GUARDRAIL_DEVIATIONS', raising=False)
    with pytest.raises(ThresholdError, match=key):
        config.resolve_thresholds('High', str(profile(tmp_path, {key: LOOSER[key]})))


@pytest.mark.parametrize('key', CAPS)
def test_a_recorded_or_stricter_caller_value_applies(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The record allows its value; a stricter value needs none."""
    monkeypatch.setenv('GUARDRAIL_DEVIATIONS', str(record(tmp_path, key, LOOSER[key])))
    loose = config.resolve_thresholds('High', str(profile(tmp_path, {key: LOOSER[key]})))
    assert getattr(loose, CAPS[key]) == LOOSER[key]
    monkeypatch.delenv('GUARDRAIL_DEVIATIONS')
    strict = config.resolve_thresholds('High', str(profile(tmp_path, {key: STRICTER[key]})))
    assert getattr(strict, CAPS[key]) == STRICTER[key]


@pytest.mark.parametrize('key', CAPS)
def test_a_value_past_the_record_fails(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A record for one value does not allow a looser one."""
    between = (LOOSER[key] + STRICTER[key]) / 2
    monkeypatch.setenv('GUARDRAIL_DEVIATIONS', str(record(tmp_path, key, between)))
    with pytest.raises(ThresholdError, match=key):
        config.resolve_thresholds('High', str(profile(tmp_path, {key: LOOSER[key]})))


def test_a_caller_profile_without_the_keys_keeps_the_tier(tmp_path: Path) -> None:
    """A caller on an older guardrails pin is not failed for a key it does not have."""
    path = str(profile(tmp_path, {}, drop=tuple(CAPS)))
    low = config.resolve_thresholds('Low', path)
    assert low.mypy_any_per_kloc_lt == config.STRICTNESS['Low'].mypy_any_per_kloc_lt
    assert low.vuln_high_max == config.STRICTNESS['Low'].vuln_high_max
