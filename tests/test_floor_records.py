"""A coverage, complexity or MI floor looser than the org one needs a record (PDO-AUDIT22-001-T20)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import scripts_floors
from scripts.org_thresholds import ThresholdError
from scripts.quality_gates import config

ROOT = Path(__file__).resolve().parent.parent
PROFILE = ROOT / 'scripts' / 'python.profile.thresholds.yml'
# key: the Thresholds name, the org value, a looser value, a stricter value
FLOORS = {
    'statement_coverage': ('coverage_line_min', 95.0, 80.0, 99.0),
    'branch_coverage': ('coverage_branch_min', 95.0, 80.0, 99.0),
    'doc_coverage': ('docstring_coverage_min', 95.0, 80.0, 99.0),
    'max_cyclomatic_complexity': ('cyclomatic_max', 8.0, 12.0, 6.0),
    'avg_cyclomatic_complexity': ('cyclomatic_avg_max', 5.0, 7.0, 4.0),
    'min_maintainability_index': ('maintainability_index_min', 40.0, 20.0, 50.0),
    'avg_maintainability_index': ('maintainability_index_avg_min', 60.0, 45.0, 70.0),
}


def profile(folder: Path, key: str, value: float) -> Path:
    """Write the org profile with one changed key."""
    lines = [
        line
        for line in PROFILE.read_text(encoding='utf-8').splitlines()
        if not line.startswith(f'{key}:')
    ]
    path = folder / 'profile.thresholds.yml'
    path.write_text('\n'.join([*lines, f'{key}: {value}']) + '\n', encoding='utf-8')
    return path


def record(folder: Path, **fields: object) -> Path:
    """Write a deviation with the given fields; ``None`` leaves a field out."""
    entry = {'approved_by': 'Engineering Lead', 'review': '2999-01-01'} | fields
    lines = [f'    {name}: {value}' for name, value in entry.items() if value is not None]
    path = folder / 'guardrail-deviations.yml'
    path.write_text('\n'.join(['deviations:', '  - id: PY-TEST-002', *lines, '']), 'utf-8')
    return path


@pytest.mark.parametrize('key', FLOORS)
def test_a_looser_floor_needs_a_record(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a deviation the gates stop and name the key."""
    monkeypatch.delenv('GUARDRAIL_DEVIATIONS', raising=False)
    looser = FLOORS[key][2]
    with pytest.raises(ThresholdError, match=f'{key} {looser:g} is looser'):
        config.resolve_thresholds('High', str(profile(tmp_path, key, looser)))


@pytest.mark.parametrize('key', FLOORS)
def test_a_recorded_floor_applies(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The record allows its value."""
    name, _, looser, _ = FLOORS[key]
    path = record(tmp_path, key=key, repo_value=looser)
    monkeypatch.setenv('GUARDRAIL_DEVIATIONS', str(path))
    loose = config.resolve_thresholds('High', str(profile(tmp_path, key, looser)))
    assert getattr(loose, name) == looser


@pytest.mark.parametrize('key', FLOORS)
def test_a_stricter_or_equal_floor_needs_no_record(
    key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Being stricter is always allowed."""
    monkeypatch.delenv('GUARDRAIL_DEVIATIONS', raising=False)
    name, org, _, stricter = FLOORS[key]
    for value in (org, stricter):
        found = config.resolve_thresholds('High', str(profile(tmp_path, key, value)))
        assert getattr(found, name) == value


@pytest.mark.parametrize(
    'fields',
    [
        {'repo_value': 90},
        {'repo_value': 80, 'approved_by': None},
        {'repo_value': 80, 'review': '2000-01-01'},
        {'repo_value': None},
        {'repo_value': 80, 'key': 'branch_coverage'},
    ],
    ids=['past-the-record', 'not-approved', 'expired', 'no-value', 'other-key'],
)
def test_an_incomplete_record_does_not_count(
    fields: dict[str, object], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The floor of 80 stays refused."""
    path = record(tmp_path, **({'key': 'statement_coverage'} | fields))
    monkeypatch.setenv('GUARDRAIL_DEVIATIONS', str(path))
    with pytest.raises(ThresholdError, match='statement_coverage'):
        config.resolve_thresholds('High', str(profile(tmp_path, 'statement_coverage', 80)))


def flat_gate(folder: Path, key: str, value: float, deviations: Path) -> int:
    """Run ``scripts_floors`` on one fully covered module with a changed profile."""
    report = folder / 'coverage.json'
    summary = {'covered_lines': 1, 'num_statements': 1, 'covered_branches': 0, 'num_branches': 0}
    report.write_text(json.dumps({'files': {'a.py': {'summary': summary}}}), encoding='utf-8')
    cc = folder / 'cc.json'
    cc.write_text(json.dumps({'a.py': []}), encoding='utf-8')
    mi = folder / 'mi.json'
    mi.write_text(json.dumps({'a.py': {'mi': 100.0}}), encoding='utf-8')
    return scripts_floors.main(
        [
            str(report),
            '--cc',
            str(cc),
            '--mi',
            str(mi),
            '--profile',
            str(profile(folder, key, value)),
            '--deviations',
            str(deviations),
        ]
    )


@pytest.mark.parametrize('key', FLOORS)
def test_flat_scripts_apply_the_same_rule(
    key: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """``python-scripts.yml`` refuses the looser profile, and takes the recorded one."""
    _, _, looser, stricter = FLOORS[key]
    absent = tmp_path / 'absent.yml'
    assert flat_gate(tmp_path, key, looser, absent) == 1
    assert f'{key} {looser:g} is looser' in capsys.readouterr().out
    assert flat_gate(tmp_path, key, looser, record(tmp_path, key=key, repo_value=looser)) == 0
    assert flat_gate(tmp_path, key, stricter, absent) == 0
