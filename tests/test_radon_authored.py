"""Tests for scripts.radon_authored: caps, floors, and fail-closed scope."""

from __future__ import annotations

from typing import Any

import pytest

from scripts import radon_authored
from scripts.radon_authored import cc_failures, mi_failures

FLOORS = {
    'max_cyclomatic_complexity': 8.0,
    'min_maintainability_index': 40.0,
    'avg_cyclomatic_complexity': 5.0,
}


def _block(name: str, cc: int) -> dict[str, Any]:
    return {'name': name, 'complexity': cc}


def test_cc_cap_is_looser_outside_quality_gates() -> None:
    data = {
        'scripts/a.py': [_block('f', 8), _block('g', 9)],
        'scripts/quality_gates/b.py': [_block('h', 5), _block('i', 6)],
    }
    assert cc_failures(data, 8.0, 5.0) == [
        'scripts/a.py:g CC 9 > 8',
        'scripts/quality_gates/b.py:i CC 6 > 5',
    ]


def test_cc_ignores_malformed_entries() -> None:
    assert cc_failures({'a.py': 'error', 'b.py': ['x']}, 8.0, 5.0) == []


def test_mi_floor_is_exclusive() -> None:
    data = {'a.py': {'mi': 40.0}, 'b.py': {'mi': 40.01}, 'c.py': 'bad'}
    assert mi_failures(data, 40.0) == ['a.py MI 40.00 <= 40']


def _patch(monkeypatch: pytest.MonkeyPatch, cc: dict[str, Any], mi: dict[str, Any]) -> None:
    monkeypatch.setattr(radon_authored, 'load_python_floors', lambda _root: FLOORS)
    monkeypatch.setattr(
        radon_authored, '_radon', lambda kind, _roots: cc if kind == 'cc' else mi
    )


def test_main_passes_and_prints_worst_values(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch(monkeypatch, {'a.py': [_block('f', 3)]}, {'a.py': {'mi': 70.0}})
    assert radon_authored.main(['all']) == 0
    out = capsys.readouterr().out
    assert 'Overall max CC (across 1 files) 3 (limit <= 8; <= 5 in scripts/quality_gates)' in out
    assert 'Minimum MI 70.0 across 1 files (must be > 40)' in out


def test_main_fails_on_a_block_over_the_cap(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch(monkeypatch, {'a.py': [_block('f', 9)]}, {'a.py': {'mi': 70.0}})
    assert radon_authored.main(['cc']) == 1
    assert 'FAIL: a.py:f CC 9 > 8' in capsys.readouterr().err


def test_main_mi_only_does_not_read_cc(monkeypatch: pytest.MonkeyPatch) -> None:
    _patch(monkeypatch, {'a.py': [_block('f', 99)]}, {'a.py': {'mi': 41.0}})
    assert radon_authored.main(['mi']) == 0


def test_main_fails_closed_when_radon_measures_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch(monkeypatch, {}, {})
    assert radon_authored.main(['all']) == 1
    assert 'radon measured no modules' in capsys.readouterr().err


def test_main_rejects_unknown_kind(capsys: pytest.CaptureFixture[str]) -> None:
    assert radon_authored.main(['nope']) == 2
    assert 'usage' in capsys.readouterr().err


def test_main_reads_argv_when_not_given(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    _patch(monkeypatch, {'a.py': [_block('f', 1)]}, {'a.py': {'mi': 70.0}})
    monkeypatch.setattr('sys.argv', ['radon_authored.py', 'cc'])
    assert radon_authored.main() == 0
    assert 'Minimum MI' not in capsys.readouterr().out


def test_radon_runs_the_real_tool_without_vendored_modules() -> None:
    data = radon_authored._radon('mi', ['scripts'])
    assert 'scripts/radon_authored.py' in data
    assert 'scripts/check_suppressions.py' not in data
    assert 'scripts/lint-doc-links.py' not in data


def test_vendored_list_matches_the_coverage_omissions() -> None:
    """The one vendored list is what coverage leaves out, so no gate sees a stray module."""
    import tomllib
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    omitted = tomllib.loads((root / 'pyproject.toml').read_text(encoding='utf-8'))['tool'][
        'coverage'
    ]['run']['omit']
    vendored = radon_authored.VENDORED_LIST.read_text(encoding='utf-8').split()
    assert vendored
    assert set(vendored) <= set(omitted)
    assert all((root / path).is_file() for path in vendored)
