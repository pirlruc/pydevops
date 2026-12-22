"""Behaviour of edge cases that kept single modules under the per-module coverage floor."""

from __future__ import annotations

import json
import runpy
import sys
import zipfile
from pathlib import Path

import pytest

from scripts import (
    consolidate_artifacts,
    export_quality_tools_requirements,
    github_actions_pins_drift,
    hypothesis_profile_check,
)
from scripts.quality_gates import gates_artifacts
from scripts.quality_gates.config import resolve_thresholds
from scripts.quality_gates.gates_format import files_to_reformat
from scripts.quality_gates.readers_bandit import bandit_finding_count
from scripts.quality_gates.readers_pip import (
    pip_audit_rows,
    pip_dict_row_vulns,
    pip_row_vulnerabilities,
    pip_tuple_row_vulns,
)
from scripts.quality_gates.readers_py_coverage import load_coverage_totals
from scripts.quality_gates.readers_ruff_jscpd import ruff_issue_count, ruff_messages_in_files
from scripts.quality_gates.readers_semgrep import (
    _result_level,
    semgrep_sarif_error_warning_counts,
)
from scripts.scorecard_cli import _with_repo_source
from scripts.scorecard_scores import _aggregate_overall_score
from scripts.scorecard_summary_core import render_markdown


SCRIPTS = Path(__file__).resolve().parent.parent / 'scripts'


def _write(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding='utf-8')


def test_bundle_zip_replaces_an_old_bundle_and_skips_itself(tmp_path: Path) -> None:
    (tmp_path / 'a.txt').write_text('a', encoding='utf-8')
    (tmp_path / 'quality_bundle.zip').write_bytes(b'stale')
    zip_path = consolidate_artifacts._write_bundle_zip(tmp_path)
    with zipfile.ZipFile(zip_path) as zf:
        assert zf.namelist() == ['a.txt']


def test_consolidate_runs_as_a_script(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv('QUALITY_OUTPUT_DIR', str(tmp_path))
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(SCRIPTS / 'consolidate_artifacts.py'), run_name='__main__')
    assert stop.value.code == 0
    assert 'quality_report.md' in capsys.readouterr().out


def test_export_requirements_main_uses_the_repository_root(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[Path] = []
    monkeypatch.setattr(
        export_quality_tools_requirements, 'export_quality_tools_requirements', seen.append
    )
    export_quality_tools_requirements.main()
    assert seen == [Path(__file__).resolve().parent.parent]


def test_export_requirements_runs_as_a_script(monkeypatch: pytest.MonkeyPatch) -> None:
    written: list[str] = []
    monkeypatch.setattr(Path, 'write_text', lambda _self, text, **_kw: written.append(text))
    runpy.run_path(str(SCRIPTS / 'export_quality_tools_requirements.py'), run_name='__main__')
    assert written
    assert written[0].startswith('# Pinned CLI tools')


def test_pin_drift_helpers_reject_mismatched_refs(tmp_path: Path) -> None:
    sha = 'a' * 40
    pins: dict[str, github_actions_pins_drift.PinEntry | str] = {
        'org/act': {'tag': 'v1', 'sha': sha}
    }
    assert github_actions_pins_drift._split_action_ref('org/act@v1') == ('org/act', 'v1')
    other = 'b' * 40
    msg = github_actions_pins_drift._uses_spec_drift(Path('w.yml'), f'org/act@{other} # v1', pins)
    assert msg == f'w.yml: org/act@{other} expected @{sha}'
    assert github_actions_pins_drift._uses_spec_drift(Path('w.yml'), 'other/act@v1', pins) is None
    ok = github_actions_pins_drift._uses_spec_drift(Path('w.yml'), f'org/act@{sha} # v1', pins)
    assert ok is None


def test_run_check_passes_silently_on_clean_files(tmp_path: Path) -> None:
    wf = tmp_path / 'ok.yml'
    wf.write_text('steps:\n  - uses: org/act@v1\n', encoding='utf-8')
    github_actions_pins_drift._run_check([wf], {'org/act': 'v1'})


def test_hypothesis_check_exit_codes(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(hypothesis_profile_check, 'check', lambda *_a: 'ok: registered')
    assert hypothesis_profile_check.main(['x', 'ci']) == 0
    monkeypatch.setattr(hypothesis_profile_check, 'check', lambda *_a: 'error: missing')
    assert hypothesis_profile_check.main(['x', 'ci', 'tests']) == 1
    assert hypothesis_profile_check.main(['x']) == 2
    assert 'usage' in capsys.readouterr().err


def test_hypothesis_check_runs_as_a_script(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, 'argv', ['hypothesis_profile_check.py'])
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(SCRIPTS / 'hypothesis_profile_check.py'), run_name='__main__')
    assert stop.value.code == 2
    assert 'usage' in capsys.readouterr().err


def test_quality_gates_module_runs_the_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv('QUALITY_OUTPUT_DIR', str(tmp_path))
    monkeypatch.setattr(sys, 'argv', ['quality_gates'])
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(SCRIPTS / 'quality_gates' / '__main__.py'), run_name='__main__')
    assert stop.value.code == 1
    assert 'Quality gate summary' in capsys.readouterr().out


def test_thresholds_ignore_a_missing_consumer_file(tmp_path: Path) -> None:
    base = resolve_thresholds('Medium', '')
    assert resolve_thresholds('Medium', str(tmp_path / 'absent.yml')) == base


def test_high_artifact_substance_and_presence(tmp_path: Path) -> None:
    check = gates_artifacts._json_artifact_substance_check
    assert check(tmp_path / 'bandit.json', 'bandit.json') == (
        False,
        'bandit.json is missing or invalid JSON',
    )
    _write(tmp_path / 'bandit.json', [])
    ok, detail = check(tmp_path / 'bandit.json', 'bandit.json')
    assert (ok, detail) == (False, 'bandit.json must be a JSON object')
    present = gates_artifacts._presence_actual_for_high_artifact
    assert present(tmp_path, 'nope.json') == (False, 'missing or empty')
    (tmp_path / 'ruff.json').write_text('', encoding='utf-8')
    assert present(tmp_path, 'ruff.json') == (False, 'missing or empty')
    (tmp_path / 'pydoclint.txt').write_text('', encoding='utf-8')
    assert present(tmp_path, 'pydoclint.txt')[0] is True


def test_files_to_reformat_without_a_report(tmp_path: Path) -> None:
    assert files_to_reformat(tmp_path) == []
    (tmp_path / 'ruff_format.txt').write_text(
        'Would reformat: a.py\nnoise\nWould reformat: b.py\n', encoding='utf-8'
    )
    assert files_to_reformat(tmp_path) == ['a.py', 'b.py']


def test_bandit_count_rejects_unusable_reports(tmp_path: Path) -> None:
    assert bandit_finding_count(tmp_path) is None
    _write(tmp_path / 'bandit.json', [1])
    assert bandit_finding_count(tmp_path) is None
    _write(tmp_path / 'bandit.json', {'results': 'x'})
    assert bandit_finding_count(tmp_path) is None
    _write(tmp_path / 'bandit.json', {'results': [1, 2]})
    assert bandit_finding_count(tmp_path) == 2


def test_pip_row_shapes() -> None:
    assert pip_tuple_row_vulns(['name', '1']) == []
    assert pip_tuple_row_vulns(['name', '1', 'x']) == []
    assert pip_tuple_row_vulns(['name', '1', [1]]) == [1]
    assert pip_dict_row_vulns({'vulns': 'x'}) == []
    assert pip_dict_row_vulns({'vulnerabilities': (1,)}) == [1]
    assert pip_row_vulnerabilities(('n', '1', [2])) == [2]
    assert pip_row_vulnerabilities({'vulns': [3]}) == [3]
    assert pip_row_vulnerabilities('text') == []
    assert pip_audit_rows([1]) == [1]
    assert pip_audit_rows({'dependencies': [2]}) == [2]
    assert pip_audit_rows({'dependencies': 'x'}) is None
    assert pip_audit_rows('x') is None


def test_coverage_totals_reject_unusable_reports(tmp_path: Path) -> None:
    assert load_coverage_totals(tmp_path) == (None, None)
    _write(tmp_path / 'coverage.json', {'totals': 'x'})
    assert load_coverage_totals(tmp_path) == (None, None)
    _write(tmp_path / 'coverage.json', {'totals': {'percent_covered': 90.0}})
    assert load_coverage_totals(tmp_path)[0] == 90.0


def test_ruff_count_shapes(tmp_path: Path) -> None:
    assert ruff_issue_count(tmp_path) == 0
    _write(tmp_path / 'ruff.json', [1, 2, 3])
    assert ruff_issue_count(tmp_path) == 3
    _write(tmp_path / 'ruff.json', 'text')
    assert ruff_issue_count(tmp_path) == 0
    assert ruff_messages_in_files(['skip', {'messages': [1]}, {'messages': 'x'}]) == 1


def test_semgrep_rejects_unusable_reports(tmp_path: Path) -> None:
    assert _result_level('not a result') is None
    assert semgrep_sarif_error_warning_counts(tmp_path) is None
    _write(tmp_path / 'semgrep.sarif', [])
    assert semgrep_sarif_error_warning_counts(tmp_path) is None
    _write(tmp_path / 'semgrep.sarif', {'runs': 'x'})
    assert semgrep_sarif_error_warning_counts(tmp_path) is None


def test_scorecard_scores_and_repo_labels() -> None:
    assert _aggregate_overall_score({'aggregateScore': 'x'}) is None
    assert _aggregate_overall_score({'aggregateScore': {'overall': 'x'}}) is None
    assert _aggregate_overall_score({'aggregateScore': {'overall': {'score': 7}}}) == 7.0
    assert _with_repo_source({'repo': 'text'}, None) == {'repo': 'text'}
    assert _with_repo_source({'repo': {'name': 'a'}}, None) == {
        'repo': {'source': 'cli', 'name': 'a'}
    }


def test_render_markdown_repo_forms() -> None:
    checks = [{'name': 'X', 'score': 9, 'reason': 'ok'}]
    assert '`github.com/o/r`' in render_markdown({'repo': 'github.com/o/r', 'checks': checks})
    assert '`—`' in render_markdown({'checks': checks})
    sarif = {'repo': {'name': 'o/r', 'source': 'sarif'}, 'checks': checks}
    assert 'URI from Scorecard SARIF metadata' in render_markdown(sarif)


def test_scorecard_summary_runs_directly_without_the_repository_on_the_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    root = str(SCRIPTS.parent)
    monkeypatch.setattr(sys, 'path', [p for p in sys.path if p not in ('', '.', root)])
    monkeypatch.setattr(sys, 'argv', ['scorecard_summary.py'])
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(SCRIPTS / 'scorecard_summary.py'), run_name='__main__')
    assert stop.value.code == 2
    assert root in sys.path
    assert 'usage: scorecard_summary.py' in capsys.readouterr().err


def test_radon_authored_runs_as_a_script(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, 'argv', ['radon_authored.py', 'nope'])
    with pytest.raises(SystemExit) as stop:
        runpy.run_path(str(SCRIPTS / 'radon_authored.py'), run_name='__main__')
    assert stop.value.code == 2
    assert 'usage' in capsys.readouterr().err


def test_load_pins_skips_entries_that_are_not_pins(tmp_path: Path) -> None:
    from scripts.github_actions_pins import _load_pins

    pin_file = tmp_path / 'pins.json'
    sha = 'c' * 40
    _write(
        pin_file,
        {
            'a/legacy': 'v1',
            'b/short': {'tag': 'v1', 'sha': 'abc'},
            'c/number': 3,
            'd/ok': {'tag': 'v2', 'sha': sha},
        },
    )
    assert _load_pins(pin_file) == {'a/legacy': 'v1', 'd/ok': {'tag': 'v2', 'sha': sha}}


def test_pins_main_is_quiet_when_nothing_changes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    import scripts.github_actions_pins as mod

    wf = tmp_path / '.github' / 'workflows' / 't.yml'
    wf.parent.mkdir(parents=True)
    wf.write_text('uses: actions/checkout@v6\n', encoding='utf-8')
    _write(
        tmp_path / '.github' / 'dependencies' / 'github-actions-pins.json',
        {'actions/checkout': 'v6'},
    )
    monkeypatch.setattr(mod, '_repo_root', lambda: tmp_path)
    monkeypatch.setattr(sys, 'argv', ['github_actions_pins'])
    mod.main()
    assert capsys.readouterr().out == ''


def test_pins_runs_as_a_script(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, 'argv', ['github_actions_pins.py', '--check'])
    runpy.run_path(str(SCRIPTS / 'github_actions_pins.py'), run_name='__main__')


def test_importing_the_package_main_runs_nothing() -> None:
    import importlib

    module = importlib.import_module('scripts.quality_gates.__main__')
    assert module.main is not None
