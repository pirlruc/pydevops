"""vulture and deptry fail the job when the caller turns the gate on (PY-QUAL-003)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts.quality_gates.gates_hygiene import gate_vulture_deptry


def _reports(
    root: Path, deptry: object = (), vulture: str | None = '', vulture_exit: str | None = '0'
) -> None:
    root.mkdir(exist_ok=True)
    if deptry is not None:
        (root / 'deptry.json').write_text(
            json.dumps(list(deptry) if isinstance(deptry, tuple) else deptry), encoding='utf-8'
        )
    if vulture is not None:
        (root / 'vulture.txt').write_text(vulture, encoding='utf-8')
    if vulture_exit is not None:
        (root / 'vulture.exit').write_text(vulture_exit + '\n', encoding='utf-8')


@pytest.fixture
def gate_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv('VULTURE_DEPTRY_GATE', 'true')


def test_gate_off_adds_no_rows(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the input, nothing is evaluated, even with findings on disk."""
    monkeypatch.delenv('VULTURE_DEPTRY_GATE', raising=False)
    _reports(tmp_path, deptry=[{'error': {'code': 'DEP002'}}])
    assert gate_vulture_deptry(tmp_path) == ([], [])


@pytest.mark.usefixtures('gate_on')
def test_clean_reports_pass(tmp_path: Path) -> None:
    """No violation and no dead code pass both rows."""
    _reports(tmp_path)
    rows, failures = gate_vulture_deptry(tmp_path)
    assert failures == []
    assert [r['gate'] for r in rows] == ['deptry (dependencies)', 'vulture (dead code)']
    assert all(r['ok'] for r in rows)


@pytest.mark.usefixtures('gate_on')
def test_deptry_violation_fails(tmp_path: Path) -> None:
    """One unused or missing dependency fails."""
    _reports(
        tmp_path,
        deptry=[
            {'error': {'code': 'DEP002', 'message': "'x' defined as a dependency but not used"}}
        ],
    )
    rows, failures = gate_vulture_deptry(tmp_path)
    assert failures == ['deptry findings']
    assert rows[0]['actual'] == '1'


@pytest.mark.usefixtures('gate_on')
def test_vulture_finding_fails(tmp_path: Path) -> None:
    """One dead-code line fails."""
    _reports(
        tmp_path, vulture="pkg/mod.py:3: unused function 'old' (60% confidence)\n", vulture_exit='3'
    )
    rows, failures = gate_vulture_deptry(tmp_path)
    assert failures == ['vulture findings']
    assert rows[1]['actual'] == '1'


@pytest.mark.usefixtures('gate_on')
@pytest.mark.parametrize(
    ('deptry', 'vulture', 'vulture_exit', 'failure'),
    [
        (None, '', '0', 'deptry report'),
        ({'not': 'a list'}, '', '0', 'deptry report'),
        ((), None, '0', 'vulture report'),
        ((), '', None, 'vulture report'),
        ((), '', '1', 'vulture report'),
        ((), "a.py:1: unused import 'os' (90% confidence)\n", '0', 'vulture report'),
    ],
)
def test_missing_or_broken_reports_fail_closed(
    tmp_path: Path, deptry: object, vulture: str | None, vulture_exit: str | None, failure: str
) -> None:
    """A missing report, a tool error, or an exit code that disagrees with the report fails."""
    _reports(tmp_path, deptry=deptry, vulture=vulture, vulture_exit=vulture_exit)
    _rows, failures = gate_vulture_deptry(tmp_path)
    assert failure in failures


def test_hypothesis_gate_off_without_profile(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """No profile input, no row."""
    from scripts.quality_gates.gates_hygiene import gate_hypothesis_profile

    monkeypatch.delenv('HYPOTHESIS_PROFILE', raising=False)
    assert gate_hypothesis_profile(tmp_path) == ([], [])


@pytest.mark.parametrize(
    ('report', 'ok'),
    [
        ("ok: profile 'ci' is derandomized\n", True),
        ("error: profile 'ci' does not set derandomize=True\n", False),
        ('', False),
        (None, False),
    ],
)
def test_hypothesis_gate_reads_the_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, report: str | None, ok: bool
) -> None:
    """Only an ok line passes; an error, an empty file, or no file fails (PY-TEST-004)."""
    from scripts.quality_gates.gates_hygiene import gate_hypothesis_profile

    monkeypatch.setenv('HYPOTHESIS_PROFILE', 'ci')
    if report is not None:
        (tmp_path / 'hypothesis_profile.txt').write_text(report, encoding='utf-8')
    rows, failures = gate_hypothesis_profile(tmp_path)
    assert rows[0]['ok'] is ok
    assert failures == ([] if ok else ['hypothesis profile'])
