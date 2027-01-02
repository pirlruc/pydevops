"""Tests for scripts.scripts_floors (PDO-SCRIPTS-001, PY-TEST-002, PY-CPLX-001, PY-CPLX-002).

Each failure kind has one passing and one failing case. A report or a metric
that is missing fails closed (CI-035).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pytest

from scripts import scripts_floors as sf

FLOORS = {
    'statement_coverage': 95.0,
    'branch_coverage': 95.0,
    'doc_coverage': 95.0,
    'max_cyclomatic_complexity': 8.0,
    'avg_cyclomatic_complexity': 5.0,
    'min_maintainability_index': 40.0,
    'avg_maintainability_index': 60.0,
}


def summary(lines: tuple[int, int], branches: tuple[int, int]) -> dict[str, Any]:
    """Return a coverage file entry with covered and total lines and branches."""
    return {
        'summary': {
            'covered_lines': lines[0],
            'num_statements': lines[1],
            'covered_branches': branches[0],
            'num_branches': branches[1],
        }
    }


def test_percent_counts_nothing_to_measure_as_complete() -> None:
    """A module without branches is not below the branch floor."""
    assert sf.percent(0, 0) == 100.0
    assert sf.percent(1, 4) == 25.0


def test_coverage_names_the_module_and_the_kind_below_the_floor() -> None:
    """Statement and branch coverage are checked per module."""
    files = {'scripts/a.py': summary((10, 10), (1, 2)), 'scripts/b.py': summary((9, 10), (0, 0))}
    assert sf.coverage_failures(files, FLOORS) == [
        'PY-TEST-002: scripts/a.py: branch coverage 50.0 < 95',
        'PY-TEST-002: scripts/b.py: statement coverage 90.0 < 95',
    ]


def test_complexity_names_the_block_over_the_maximum() -> None:
    """A block over the maximum fails, with its module and name."""
    cc = {'scripts/a.py': [{'name': 'big', 'complexity': 9}, {'name': 'ok', 'complexity': 1}]}
    assert sf.complexity_failures(cc, ['scripts/a.py'], FLOORS) == [
        'PY-CPLX-001: scripts/a.py: big has CC 9 > 8',
    ]


def test_complexity_fails_an_average_over_the_limit() -> None:
    """Blocks under the maximum can still raise the average over its limit."""
    cc = {'scripts/a.py': [{'name': 'f', 'complexity': 6}, {'name': 'g', 'complexity': 7}]}
    assert sf.complexity_failures(cc, ['scripts/a.py'], FLOORS) == [
        'PY-CPLX-001: average CC 6.50 > 5',
    ]


def test_complexity_fails_a_module_radon_did_not_measure() -> None:
    """A radon error entry or a missing module is a failure, not a pass."""
    cc: dict[str, Any] = {'scripts/a.py': {'error': 'invalid syntax'}}
    assert sf.complexity_failures(cc, ['scripts/a.py', 'scripts/b.py'], FLOORS) == [
        'PY-CPLX-001: scripts/a.py: radon cc has no result',
        'PY-CPLX-001: scripts/b.py: radon cc has no result',
    ]


def test_complexity_skips_a_block_without_a_number() -> None:
    """A block without a complexity value is not counted."""
    rows, missing = sf.measured_blocks(
        {'a.py': [{'name': 'x'}, 'junk', {'complexity': 2}]}, ['a.py']
    )
    assert rows == [('a.py', 'None', 2.0)]
    assert not missing


@pytest.mark.parametrize(
    ('entry', 'value'),
    [({'mi': 50}, 50.0), ({'mi': True}, None), ({'mi': '50'}, None), (None, None)],
)
def test_number_reads_only_a_numeric_value(entry: Any, value: float | None) -> None:
    """A boolean, a string or a missing entry is not a measurement."""
    assert sf.number(entry, 'mi') == value


def test_maintainability_uses_the_recorded_floor_of_a_module() -> None:
    """A deviation can record a lower floor for one module, and only for it."""
    mi = {'a.py': {'mi': 35.0}, 'b.py': {'mi': 35.0}, 'c.py': {'mi': 100.0}, 'd.py': {'mi': 100.0}}
    found = sf.maintainability_failures(mi, sorted(mi), FLOORS, {'a.py': 30.0})
    assert found == ['PY-CPLX-002: b.py: MI 35.00 < 40']


def test_maintainability_fails_an_average_under_the_limit() -> None:
    """Every module over the minimum can still leave the average under its limit."""
    mi = {'a.py': {'mi': 50.0}}
    assert sf.maintainability_failures(mi, ['a.py'], FLOORS, {}) == [
        'PY-CPLX-002: average MI 50.00 < 60',
    ]


def test_maintainability_fails_a_module_radon_did_not_measure() -> None:
    """No MI result is a failure, and no average is computed from nothing."""
    assert sf.maintainability_failures({}, ['a.py'], FLOORS, {}) == [
        'PY-CPLX-002: a.py: radon mi has no result',
    ]


def test_recorded_floor_parses_path_and_value() -> None:
    """PATH=VALUE gives a path and a number."""
    assert sf.recorded_floor('scripts/a.py=35') == ('scripts/a.py', 35.0)


@pytest.mark.parametrize('text', ['scripts/a.py', '=35', 'scripts/a.py=low'])
def test_recorded_floor_refuses_other_text(text: str) -> None:
    """A path without a numeric value is an argument error."""
    with pytest.raises(argparse.ArgumentTypeError):
        sf.recorded_floor(text)


def test_report_without_modules_fails() -> None:
    """An empty report means nothing was measured (CI-035)."""
    assert sf.report_failures({'files': {}}, ({}, {}), FLOORS, {}) == [
        'the coverage report has no modules, so nothing was checked',
    ]


def test_report_without_branch_data_fails() -> None:
    """A report from coverage without branch = true cannot pass the branch floor."""
    report = {'files': {'a.py': {'summary': {'covered_lines': 1, 'num_statements': 1}}}}
    assert sf.report_failures(report, ({}, {}), FLOORS, {}) == [
        'a.py: the coverage report has no branch data; run it with branch = true',
    ]


def test_report_fails_a_recorded_floor_for_an_unmeasured_module() -> None:
    """A stale deviation entry is reported instead of being ignored."""
    report = {'files': {'a.py': summary((1, 1), (0, 0))}}
    assert sf.report_failures(report, ({}, {}), FLOORS, {'gone.py': 30.0}) == [
        'recorded MI floor for gone.py, which the report does not measure',
    ]


def write_json(path: Path, data: Any) -> Path:
    """Write ``data`` as JSON and return the path."""
    path.write_text(json.dumps(data), encoding='utf-8')
    return path


@pytest.fixture
def inputs(tmp_path: Path) -> list[str]:
    """Return the arguments of a run in which one module meets every floor."""
    profile = tmp_path / 'profile.yml'
    profile.write_text(''.join(f'{k}: {v}\n' for k, v in FLOORS.items()), encoding='utf-8')
    report = write_json(tmp_path / 'coverage.json', {'files': {'a.py': summary((4, 4), (2, 2))}})
    cc = write_json(tmp_path / 'cc.json', {'a.py': [{'name': 'f', 'complexity': 2}]})
    mi = write_json(tmp_path / 'mi.json', {'a.py': {'mi': 80.0, 'rank': 'A'}})
    return [str(report), '--cc', str(cc), '--mi', str(mi), '--profile', str(profile)]


def test_main_passes_when_every_module_meets_its_floors(
    inputs: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit 0 and print the number of modules."""
    assert sf.main(inputs) == 0
    assert capsys.readouterr().out == 'modules checked: 1\n'


def test_main_prints_one_error_line_per_failure(
    inputs: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Exit 1 and print a workflow error annotation."""
    write_json(tmp_path / 'mi.json', {'a.py': {'mi': 30.0}})
    record = tmp_path / 'deviations.yml'
    record.write_text(
        'deviations:\n  - id: PY-CPLX-002\n    key: min_maintainability_index\n'
        '    repo_value: 35\n    approved_by: x\n    review: 2999-01-01\n',
        encoding='utf-8',
    )
    argv = [*inputs, '--deviations', str(record), '--recorded-mi', 'a.py=35']
    assert sf.main(argv) == 1
    assert capsys.readouterr().out.splitlines()[1:] == [
        '::error::PY-CPLX-002: a.py: MI 30.00 < 35',
        '::error::PY-CPLX-002: average MI 30.00 < 60',
    ]


@pytest.mark.parametrize(
    ('name', 'text'),
    [('cc.json', '[]'), ('mi.json', '{'), ('profile.yml', 'statement_coverage: 95\n')],
)
def test_main_fails_closed_on_an_unreadable_input(
    inputs: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str], name: str, text: str
) -> None:
    """A list root, broken JSON, or a profile without every key is an error (CI-022)."""
    (tmp_path / name).write_text(text, encoding='utf-8')
    assert sf.main(inputs) == 1
    assert capsys.readouterr().out.startswith('::error::cannot check the floors: ')


def test_main_fails_closed_on_a_missing_file(
    inputs: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing report is an error."""
    (tmp_path / 'coverage.json').unlink()
    assert sf.main(inputs) == 1
    assert 'cannot check the floors' in capsys.readouterr().out


def test_report_fails_an_authored_module_it_does_not_measure() -> None:
    """A module no test imports is not measured; that is a failure (CI-035, PY-TEST-002)."""
    report = {'files': {'scripts/a.py': summary((1, 1), (0, 0))}}
    found = sf.report_failures(
        report, ({}, {}), FLOORS, {}, authored=['scripts/a.py', './scripts/b.py']
    )
    assert found == [
        'PY-TEST-002: scripts/b.py is authored but the coverage report does not measure it'
    ]


def test_report_accepts_authored_modules_that_are_all_measured() -> None:
    """Every authored module in the report adds no failure."""
    report = {'files': {'scripts/a.py': summary((1, 1), (0, 0))}}
    cc = {'scripts/a.py': [{'name': 'f', 'complexity': 1}]}
    mi = {'scripts/a.py': {'mi': 90.0}}
    assert sf.report_failures(report, (cc, mi), FLOORS, {}, authored=['scripts/a.py']) == []


def test_main_reads_the_authored_list(
    inputs: list[str], tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """--authored names the modules the report must contain."""
    authored = tmp_path / 'authored'
    authored.write_text('a.py\nunused.py\n\n', encoding='utf-8')
    assert sf.main([*inputs, '--authored', str(authored)]) == 1
    assert (
        'unused.py is authored but the coverage report does not measure it'
        in capsys.readouterr().out
    )
