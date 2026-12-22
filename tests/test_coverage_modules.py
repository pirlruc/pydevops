"""Tests for scripts.coverage_modules: each authored module must meet both floors."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import coverage_modules

PROFILE = Path(__file__).resolve().parent.parent / 'scripts' / 'python.profile.thresholds.yml'


def _entry(stmts: int, covered: int, branches: int, covered_branches: int) -> dict[str, object]:
    return {
        'summary': {
            'num_statements': stmts,
            'covered_lines': covered,
            'num_branches': branches,
            'covered_branches': covered_branches,
        }
    }


def _run(tmp_path: Path, files: object, authored: str) -> int:
    report = tmp_path / 'coverage.json'
    report.write_text(json.dumps({'files': files}), encoding='utf-8')
    names = tmp_path / 'authored.txt'
    names.write_text(authored, encoding='utf-8')
    return coverage_modules.main([str(report), '--profile', str(PROFILE), '--authored', str(names)])


def test_every_module_at_the_floor_passes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {'a.py': _entry(100, 95, 20, 19), 'b.py': _entry(0, 0, 0, 0)}
    assert _run(tmp_path, files, 'a.py\nb.py\n') == 0
    assert '2 modules' in capsys.readouterr().out


def test_a_weak_module_fails_although_the_total_would_pass(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    files = {'a.py': _entry(1000, 1000, 100, 100), 'b.py': _entry(10, 9, 10, 9)}
    assert _run(tmp_path, files, 'a.py\nb.py\n') == 1
    out = capsys.readouterr().out
    assert 'b.py: statement coverage 90.0 < 95' in out
    assert 'b.py: branch coverage 90.0 < 95' in out
    assert 'a.py' not in out


def test_an_authored_module_missing_from_the_report_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(tmp_path, {'a.py': _entry(10, 10, 2, 2)}, 'a.py\n./b.py\n') == 1
    assert 'b.py is authored but the coverage report does not measure it' in capsys.readouterr().out


def test_an_empty_report_fails_closed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert _run(tmp_path, {}, 'a.py\n') == 1
    assert 'no modules' in capsys.readouterr().out


def test_a_report_without_branch_data_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    entry = {'summary': {'num_statements': 1, 'covered_lines': 1}}
    assert _run(tmp_path, {'a.py': entry}, 'a.py\n') == 1
    assert 'no branch data' in capsys.readouterr().out


def test_an_empty_authored_list_fails_closed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert _run(tmp_path, {'a.py': _entry(1, 1, 0, 0)}, '\n') == 1
    assert 'names no authored module' in capsys.readouterr().out


def test_unreadable_inputs_fail_closed(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = coverage_modules.main(
        [str(tmp_path / 'none.json'), '--profile', str(PROFILE), '--authored', str(tmp_path)]
    )
    assert code == 1
    assert 'cannot check the coverage floors' in capsys.readouterr().out


def test_runs_as_a_script(monkeypatch: pytest.MonkeyPatch) -> None:
    import runpy
    import sys

    monkeypatch.setattr(sys, 'argv', ['coverage_modules.py'])
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(PROFILE.parent / 'coverage_modules.py'), run_name='__main__')
    assert stop.value.code == 2
