"""``ruff format --check`` fails the job at every strictness level (PY-QUAL-001, PY-RUN-002)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest
import yaml

from scripts.quality_gates.evaluation import collect_gate_results
from scripts.quality_gates.gates_format import gate_ruff_format

from tests.test_list_inputs import RUFF_ACTION, _dirs, _ruff_step_script, _stub


def _report(root: Path, text: str, code: str | None) -> None:
    (root / 'ruff_format.txt').write_text(text, encoding='utf-8')
    if code is not None:
        (root / 'ruff_format.exit').write_text(code + '\n', encoding='utf-8')


def test_clean_report_passes(tmp_path: Path) -> None:
    """Exit 0 and no listed file pass."""
    _report(tmp_path, '3 files already formatted\n', '0')
    rows, failures = gate_ruff_format(tmp_path)
    assert failures == []
    assert rows[0]['ok'] is True


def test_reformat_names_the_files(tmp_path: Path) -> None:
    """Exit 1 fails and the message names each file."""
    _report(
        tmp_path,
        'Would reformat: a/b.py\nWould reformat: c.py\n2 files would be reformatted\n',
        '1',
    )
    rows, failures = gate_ruff_format(tmp_path)
    assert failures == ['ruff format']
    assert 'a/b.py' in str(rows[0]['actual'])
    assert 'c.py' in str(rows[0]['actual'])


@pytest.mark.parametrize('code', [None, '2', 'x'])
def test_missing_or_error_fails_closed(tmp_path: Path, code: str | None) -> None:
    """A missing exit file, a ruff error, or junk fails."""
    _report(tmp_path, 'error\n', code)
    _, failures = gate_ruff_format(tmp_path)
    assert failures == ['ruff format report']


def test_missing_report_fails_closed(tmp_path: Path) -> None:
    """No report at all fails."""
    assert gate_ruff_format(tmp_path)[1] == ['ruff format report']


@pytest.mark.parametrize('level', ['Low', 'Medium', 'High'])
def test_engine_fails_on_reformat_at_every_level(tmp_path: Path, level: str) -> None:
    """The engine carries the row and the failure at each level."""
    _report(tmp_path, 'Would reformat: x.py\n', '1')
    rows, failures = collect_gate_results(tmp_path, level)
    assert 'ruff format' in failures
    assert any(r['gate'] == 'ruff format --check' for r in rows)


def _step_env(tmp_path: Path, bindir: Path, out: Path, **extra: str) -> dict[str, str]:
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{bindir}:/usr/bin:/bin',
            'HOME': str(tmp_path),
            'WS': str(tmp_path),
            'WD': 'app',
            'OUT': str(out),
            'TMP': str(tmp_path),
            'GENERATED': '',
            'GITHUB_ACTION_PATH': str(RUFF_ACTION.parent),
        }
    )
    env.update(extra)
    return env


def test_action_records_the_format_exit_code(tmp_path: Path) -> None:
    """The action saves ruff's exit code instead of swallowing it."""
    app, bindir = _dirs(tmp_path)
    out = app / 'out'
    out.mkdir()
    _stub(
        bindir,
        'ruff',
        '#!/bin/sh\nif [ "$1" = format ]; then echo "Would reformat: q.py"; exit 1; fi\necho "[]"\n',
    )
    result = subprocess.run(
        ['/bin/bash', '-c', _ruff_step_script()],
        check=False,
        capture_output=True,
        text=True,
        env=_step_env(tmp_path, bindir, out),
    )
    assert result.returncode == 0, result.stderr
    assert (out / 'ruff_format.exit').read_text(encoding='utf-8').strip() == '1'
    assert gate_ruff_format(out)[1] == ['ruff format']


def _config_script() -> str:
    action = yaml.safe_load(RUFF_ACTION.read_text(encoding='utf-8'))
    for step in action['runs']['steps']:
        if step.get('name') == 'Write docstring lint configuration':
            return str(step['run'])
    raise AssertionError('no config step')


def test_config_extends_the_callers_selection(tmp_path: Path) -> None:
    """The temporary config adds E, F, D and does not replace the caller's select (CI-051)."""
    app, bindir = _dirs(tmp_path)
    (app / 'pyproject.toml').write_text('[tool.ruff.lint]\nselect = ["I"]\n', encoding='utf-8')
    env = _step_env(tmp_path, bindir, app / 'out', INPUT_DOCSTRING_FORMAT='google')
    result = subprocess.run(
        ['/bin/bash', '-c', _config_script()], check=False, capture_output=True, text=True, env=env
    )
    assert result.returncode == 0, result.stderr
    text = (tmp_path / 'ruff-qaas.toml').read_text(encoding='utf-8')
    assert 'extend-select = ["E", "F", "D"]' in text
    assert '\nselect' not in text
    assert str(app / 'pyproject.toml') in text


def test_config_without_a_project_file_still_selects(tmp_path: Path) -> None:
    """With no project file the config still lints E, F, D."""
    app, bindir = _dirs(tmp_path)
    env = _step_env(tmp_path, bindir, app / 'out', INPUT_DOCSTRING_FORMAT='numpy')
    subprocess.run(
        ['/bin/bash', '-c', _config_script()], check=True, capture_output=True, text=True, env=env
    )
    text = (tmp_path / 'ruff-qaas.toml').read_text(encoding='utf-8')
    assert '["E", "F", "D"]' in text
    assert 'convention = "numpy"' in text


def test_reads_the_diagnostic_form_of_ruff_0_16(tmp_path: Path) -> None:
    """Ruff 0.16 prints a diagnostic with a ``-->`` location; each file is named once."""
    report = (
        'unformatted: File would be reformatted\n'
        ' --> src/pkg/__init__.py:5:12\n'
        '  |\n'
        'unformatted: File would be reformatted\n'
        '  --> tests/test_stats.py:15:42\n'
        'unformatted: File would be reformatted\n'
        '  --> tests/test_stats.py:20:1\n'
        '\n2 files would be reformatted\n'
    )
    _report(tmp_path, report, '1')
    rows, failed = gate_ruff_format(tmp_path)
    assert failed == ['ruff format']
    assert (
        rows[0]['actual']
        == '2 files would be reformatted: src/pkg/__init__.py, tests/test_stats.py'
    )
