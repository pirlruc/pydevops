"""Tests for ``scripts.quality_gates``."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from scripts import quality_gates as qg


@pytest.fixture
def tmp_out(tmp_path: Path) -> Path:
    """Fresh output directory with minimal Low-tier artifacts."""
    d = tmp_path / 'out'
    d.mkdir()
    (d / 'coverage.json').write_text(
        json.dumps({'totals': {'percent_covered': 100.0, 'percent_branches_covered': 100.0}}),
        encoding='utf-8',
    )
    (d / 'pylint.json').write_text('[]', encoding='utf-8')
    (d / 'pylint_score.txt').write_text('Your code has been rated at 10.00/10', encoding='utf-8')
    (d / 'radon_cc.json').write_text(
        json.dumps({'mod.py': [{'type': 'function', 'complexity': 2}]}),
        encoding='utf-8',
    )
    (d / 'radon_mi.json').write_text(
        json.dumps({'mod.py': {'mi': 80.0, 'rank': 'A'}}),
        encoding='utf-8',
    )
    (d / 'jscpd-report.json').write_text(
        json.dumps({'statistics': {'total': {'percentage': 0.0}}}),
        encoding='utf-8',
    )
    (d / 'cloc.json').write_text(
        json.dumps({'Python': {'code': 100, 'comment': 10}}),
        encoding='utf-8',
    )
    (d / 'interrogate.txt').write_text('TOTAL COVERAGE: 100%\n', encoding='utf-8')
    (d / 'pydoclint.txt').write_text('', encoding='utf-8')
    (d / 'ruff.json').write_text('[]', encoding='utf-8')
    (d / 'ruff_format.txt').write_text('2 files already formatted\n', encoding='utf-8')
    (d / 'ruff_format.exit').write_text('0\n', encoding='utf-8')
    (d / 'pip_audit.json').write_text('[]', encoding='utf-8')
    (d / 'grype.json').write_text(json.dumps({'matches': []}), encoding='utf-8')
    (d / 'gitleaks.json').write_text('[]', encoding='utf-8')
    (d / 'semgrep.sarif').write_text(
        json.dumps(
            {
                'version': '2.1.0',
                'runs': [{'tool': {'driver': {'name': 'semgrep'}}, 'results': []}],
            },
        ),
        encoding='utf-8',
    )
    (d / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    (d / 'pytest_exit_code.txt').write_text('0\n', encoding='utf-8')
    lp_dir = d / 'mypy-reports' / 'lineprecision'
    lp_dir.mkdir(parents=True)
    (lp_dir / 'lineprecision.txt').write_text(
        'Name                                          Lines  Precise  Imprecise  Any  Empty  Unanalyzed\n'
        '-----------------------------------------------------------------------------------------------\n'
        'mod                                             100      100          0    0      0           0\n',
        encoding='utf-8',
    )
    ae_dir = d / 'mypy-reports' / 'anyexprs'
    ae_dir.mkdir(parents=True)
    (ae_dir / 'any-exprs.txt').write_text(
        '                                        Name   Anys   Exprs   Coverage\n'
        '----------------------------------------------------------------------\n'
        '                                       mod      0     100    100.00%\n'
        '                                      Total      0     100    100.00%\n',
        encoding='utf-8',
    )
    return d


def test_evaluate_low_passes(tmp_out: Path) -> None:
    """Low strictness passes with generous thresholds."""
    passed, rows = qg.evaluate(tmp_out, 'Low')
    assert passed
    assert any(r['gate'] == 'Pylint score' for r in rows)


def test_high_fails_missing_artifact(tmp_out: Path) -> None:
    """High strictness fails when a required artifact is missing."""
    (tmp_out / 'bandit.json').unlink()
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any('bandit.json' in r.get('gate', '') for r in rows)


def test_high_fails_missing_pydoclint_artifact(tmp_out: Path) -> None:
    """High strictness requires pydoclint.txt so a missing run cannot masquerade as zero issues."""
    (tmp_out / 'pydoclint.txt').unlink()
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any('pydoclint.txt' in str(r.get('gate', '')) for r in rows)


def test_high_passes_with_full_artifacts(tmp_out: Path) -> None:
    """High strictness passes when artifacts meet stricter numeric gates."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, _rows = qg.evaluate(tmp_out, 'High')
    assert passed


def test_low_has_no_semgrep_gate_rows(tmp_out: Path) -> None:
    """Semgrep SARIF policy is off at Low and on at Medium and High."""
    passed, rows = qg.evaluate(tmp_out, 'Low')
    assert passed
    assert not any('Semgrep' in str(r.get('gate', '')) for r in rows)


def test_high_semgrep_error_level_fails(tmp_out: Path) -> None:
    """High tier fails when SARIF contains an error-level result."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    (tmp_out / 'semgrep.sarif').write_text(
        json.dumps(
            {
                'version': '2.1.0',
                'runs': [
                    {
                        'tool': {'driver': {'name': 'semgrep'}},
                        'results': [{'ruleId': 'x', 'level': 'error'}],
                    },
                ],
            },
        ),
        encoding='utf-8',
    )
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any(r.get('gate') == 'Semgrep (error-level)' for r in rows)


def test_high_semgrep_six_warnings_fail(tmp_out: Path) -> None:
    """High tier allows at most five warning-level SARIF results."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    results = [{'ruleId': f'w{i}', 'level': 'warning'} for i in range(6)]
    (tmp_out / 'semgrep.sarif').write_text(
        json.dumps(
            {
                'version': '2.1.0',
                'runs': [{'tool': {'driver': {'name': 'semgrep'}}, 'results': results}],
            },
        ),
        encoding='utf-8',
    )
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any(r.get('gate') == 'Semgrep (warning-level)' and r.get('ok') is False for r in rows)


def test_engine_semgrep_shield_only_respects_strictness(
    tmp_out: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """CLI --semgrep-shield-only passes for Low without evaluating other gates."""
    monkeypatch.setenv('QUALITY_OUTPUT_DIR', str(tmp_out))
    monkeypatch.setenv('STRICTNESS_LEVEL', 'Low')
    monkeypatch.setattr(sys, 'argv', ['x', '--semgrep-shield-only'])
    assert qg.main() == 0


def test_bandit_findings_fail_high(tmp_out: Path) -> None:
    """High tier allows zero Bandit findings; any result fails."""
    (tmp_out / 'bandit.json').write_text(
        json.dumps({'results': [{'test_id': 'B101'}]}),
        encoding='utf-8',
    )
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any(r.get('gate') == 'Bandit (SAST)' for r in rows)


def test_bandit_findings_within_medium_cap_passes(tmp_out: Path) -> None:
    """Medium tier allows up to three Bandit findings."""
    (tmp_out / 'bandit.json').write_text(
        json.dumps({'results': [{'i': 1}, {'i': 2}, {'i': 3}]}),
        encoding='utf-8',
    )
    passed, _ = qg.evaluate(tmp_out, 'Medium')
    assert passed


def test_bandit_findings_exceed_medium_cap_fails(tmp_out: Path) -> None:
    """More than three Bandit findings fails Medium."""
    (tmp_out / 'bandit.json').write_text(
        json.dumps({'results': [{'i': i} for i in range(4)]}),
        encoding='utf-8',
    )
    passed, _ = qg.evaluate(tmp_out, 'Medium')
    assert not passed


def test_high_fails_missing_pytest_exit(tmp_out: Path) -> None:
    """High tier requires pytest_exit_code.txt from the test phase."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    (tmp_out / 'pytest_exit_code.txt').unlink()
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any(r.get('gate') == 'Pytest exit code' for r in rows)


def test_high_strictness_normalized_from_lowercase(tmp_out: Path) -> None:
    """STRICTNESS_LEVEL casing must not bypass High rules."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    assert qg.evaluate(tmp_out, 'high')[0]
    assert qg.normalized_strictness_level('HIGH') == 'High'


def test_pylint_gate_fails_low_score(tmp_out: Path) -> None:
    """Pylint below threshold fails."""
    (tmp_out / 'pylint_score.txt').write_text('rated at 5.0/10', encoding='utf-8')
    passed, _rows = qg.evaluate(tmp_out, 'Medium')
    assert not passed


def test_pytest_nonzero_exit_fails(tmp_out: Path) -> None:
    """Recorded pytest exit code non-zero fails the gate."""
    (tmp_out / 'pytest_exit_code.txt').write_text('1\n', encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'Low')
    assert not passed
    assert any(r.get('gate') == 'Pytest exit code' for r in rows)


def test_grype_non_object_json_fails(tmp_out: Path) -> None:
    """Grype JSON root must be an object so counts are trustworthy."""
    (tmp_out / 'grype.json').write_text('[]', encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert not passed
    assert any('Grype report' in str(r.get('gate', '')) for r in rows)


def test_pip_audit_missing_fails(tmp_out: Path) -> None:
    """Missing pip_audit.json should fail via report-shape row, not pass as zero vulns."""
    (tmp_out / 'pip_audit.json').unlink()
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert not passed
    assert any('pip-audit report' in str(r.get('gate', '')) for r in rows)


def test_cyclomatic_high_limit(tmp_out: Path) -> None:
    """High tier rejects complexity >= 6 (max allowed 5)."""
    (tmp_out / 'radon_cc.json').write_text(
        json.dumps({'x.py': [{'type': 'function', 'complexity': 6}]}),
        encoding='utf-8',
    )
    passed, _rows = qg.evaluate(tmp_out, 'High')
    assert not passed


def test_maintainability_high_limit(tmp_out: Path) -> None:
    """High tier requires minimum MI >= 60."""
    (tmp_out / 'radon_mi.json').write_text(
        json.dumps({'x.py': {'mi': 45.0, 'rank': 'A'}}),
        encoding='utf-8',
    )
    passed, _rows = qg.evaluate(tmp_out, 'High')
    assert not passed


@pytest.mark.usefixtures('no_org_deny_list')
def test_license_gate_dedupes_multiple_patterns_per_package(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """One SBOM package matching several deny substrings yields one hit line, not several."""
    from scripts import license_gate

    sbom = tmp_path / 'sbom.json'
    sbom.write_text(
        json.dumps({'packages': [{'name': 'badlib', 'licenseConcluded': 'GPL-3.0-only'}]}),
        encoding='utf-8',
    )
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_DENY_LIST', json.dumps(['gpl', 'gpl-3.0']))
    assert license_gate.main() == 1
    err = capsys.readouterr().err
    assert err.count('badlib') == 1
    assert 'gpl' in err and 'gpl-3.0' in err


@pytest.mark.usefixtures('no_org_deny_list')
def test_license_gate_invalid_sbom_json(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Malformed SPDX JSON yields a distinct exit code."""
    from scripts import license_gate

    sbom = tmp_path / 'sbom.json'
    sbom.write_text('{not-json', encoding='utf-8')
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_DENY_LIST', '[]')
    assert license_gate.main() == 3


@pytest.mark.usefixtures('no_org_deny_list')
def test_license_gate_hits(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """license_gate returns 1 when a denied license matches."""
    from scripts import license_gate

    sbom = tmp_path / 'sbom.json'
    sbom.write_text(
        json.dumps(
            {
                'packages': [
                    {'name': 'bad', 'licenseConcluded': 'GPL-3.0-only'},
                ],
            },
        ),
        encoding='utf-8',
    )
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_DENY_LIST', '["gpl-3.0"]')
    assert license_gate.main() == 1


def test_vulnerabilities_high_severity_fails_medium_tier(tmp_out: Path) -> None:
    """Medium tier allows zero high-severity vulns; a single HIGH finding fails."""
    (tmp_out / 'pip_audit.json').write_text(
        json.dumps([{'vulns': [{'id': 'h1', 'severity': 'HIGH', 'description': ''}]}]),
        encoding='utf-8',
    )
    passed, _ = qg.evaluate(tmp_out, 'Medium')
    assert not passed


def test_vulnerabilities_sum_pip_audit_and_grype(tmp_out: Path) -> None:
    """pip-audit and Grype highs are summed (not max) for a conservative gate."""
    (tmp_out / 'pip_audit.json').write_text(
        json.dumps([{'vulns': [{'id': 'h1', 'severity': 'HIGH', 'description': ''}]}]),
        encoding='utf-8',
    )
    (tmp_out / 'grype.json').write_text(
        json.dumps({'matches': [{'vulnerability': {'severity': 'High'}}]}),
        encoding='utf-8',
    )
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert not passed
    high_row = next(r for r in rows if r.get('gate') == 'Vulnerabilities (High)')
    assert high_row['actual'] == '2'


def test_vulnerabilities_fail_medium(tmp_out: Path) -> None:
    """Too many medium vulnerabilities fails Medium tier."""
    vulns = [{'id': f'm{i}', 'severity': 'medium', 'description': ''} for i in range(15)]
    (tmp_out / 'pip_audit.json').write_text(json.dumps([{'vulns': vulns}]), encoding='utf-8')
    passed, _ = qg.evaluate(tmp_out, 'Medium')
    assert not passed


def test_high_fails_when_cloc_missing_python_section(tmp_out: Path) -> None:
    """High-tier substance check rejects empty cloc.json."""
    (tmp_out / 'cloc.json').write_text('{}', encoding='utf-8')
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any('cloc.json' in str(r.get('gate', '')) for r in rows)


def test_pr_comment_malformed_gates_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """PR comment script tolerates invalid gates.json."""
    from scripts import pr_comment_markdown

    monkeypatch.setenv('QUALITY_OUTPUT_DIR', str(tmp_path))
    (tmp_path / 'gates.json').write_text('{', encoding='utf-8')
    assert pr_comment_markdown.main() == 0
    assert 'could not be parsed as JSON' in capsys.readouterr().out


def test_consolidate_malformed_gates_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Consolidation tolerates invalid gates.json and still writes the report."""
    from scripts import consolidate_artifacts

    monkeypatch.setenv('QUALITY_OUTPUT_DIR', str(tmp_path))
    (tmp_path / 'gates.json').write_text('{', encoding='utf-8')
    assert consolidate_artifacts.main() == 0
    body = (tmp_path / 'quality_report.md').read_text(encoding='utf-8')
    assert 'not valid JSON' in body
    assert 'FAILED' in body


def test_main_cli_exit_code(tmp_out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """main() respects STRICTNESS_LEVEL and QUALITY_OUTPUT_DIR."""
    monkeypatch.setenv('QUALITY_OUTPUT_DIR', str(tmp_out))
    monkeypatch.setenv('STRICTNESS_LEVEL', 'Low')
    monkeypatch.setattr(sys, 'argv', ['scripts.quality_gates'])
    assert qg.main() == 0


def test_duplication_gate_fails_when_jscpd_report_missing(tmp_out: Path) -> None:
    """Missing or unreadable jscpd-report.json must not skip the duplication gate."""
    (tmp_out / 'jscpd-report.json').unlink()
    passed, rows = qg.evaluate(tmp_out, 'Low')
    assert not passed
    assert any(r.get('gate') == 'Duplication (jscpd)' and r.get('ok') is False for r in rows)


def test_mypy_low_skips_when_reports_absent(tmp_out: Path) -> None:
    """Low tier skips mypy gates when no mypy report artifacts exist."""
    import shutil

    shutil.rmtree(tmp_out / 'mypy-reports')
    passed, rows = qg.evaluate(tmp_out, 'Low')
    assert passed
    assert not any('Mypy' in str(r.get('gate', '')) for r in rows)


def test_mypy_medium_fails_low_type_coverage(tmp_out: Path) -> None:
    """Medium tier enforces mypy any-exprs coverage floor."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    ae = tmp_out / 'mypy-reports' / 'anyexprs' / 'any-exprs.txt'
    ae.write_text(
        'Name Anys Exprs Coverage\n---\nm 50 100 50.00%\nTotal 50 100 50.00%\n',
        encoding='utf-8',
    )
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert not passed
    assert any(
        r.get('gate') == 'Mypy type coverage (any-exprs)' and r.get('ok') is False for r in rows
    )


def test_mypy_medium_fails_any_density(tmp_out: Path) -> None:
    """Medium tier caps any-expression density per KLoC (cloc SLOC)."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    ae = tmp_out / 'mypy-reports' / 'anyexprs' / 'any-exprs.txt'
    ae.write_text(
        'Name Anys Exprs Coverage\n---\nm 5 100 95.00%\nTotal 5 100 95.00%\n',
        encoding='utf-8',
    )
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert not passed
    assert any(
        r.get('gate') == 'Mypy any-expression density' and r.get('ok') is False for r in rows
    )


def test_mypy_high_fails_imprecision(tmp_out: Path) -> None:
    """High tier requires imprecision share below 25%."""
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    lp = tmp_out / 'mypy-reports' / 'lineprecision' / 'lineprecision.txt'
    lp.write_text(
        'Name                                          Lines  Precise  Imprecise  Any  Empty  Unanalyzed\n'
        '-----------------------------------------------------------------------------------------------\n'
        'm                                               100       70         30    0      0           0\n',
        encoding='utf-8',
    )
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any(
        r.get('gate') == 'Mypy imprecision (lineprecision)' and r.get('ok') is False for r in rows
    )


def test_high_fails_missing_mypy_any_exprs_report(tmp_out: Path) -> None:
    """High tier requires parseable mypy any-exprs report artifact."""
    (tmp_out / 'mypy-reports' / 'anyexprs' / 'any-exprs.txt').unlink()
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any('mypy-reports/anyexprs/any-exprs.txt' in str(r.get('gate', '')) for r in rows)


def test_high_fails_unparseable_mypy_any_exprs_substance(tmp_out: Path) -> None:
    """High tier rejects any-exprs report that exists but cannot be parsed."""
    (tmp_out / 'mypy-reports' / 'anyexprs' / 'any-exprs.txt').write_text(
        'not-a-valid-report\n', encoding='utf-8'
    )
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any(
        'mypy any-exprs report missing parseable totals' in str(r.get('actual', '')) for r in rows
    )


def test_mypy_low_skips_type_coverage_when_any_exprs_missing(tmp_out: Path) -> None:
    """Low tier skips mypy type coverage when only lineprecision exists."""
    (tmp_out / 'mypy-reports' / 'anyexprs' / 'any-exprs.txt').unlink()
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'Low')
    assert passed
    assert not any(r.get('gate') == 'Mypy type coverage (any-exprs)' for r in rows)


def test_mypy_medium_skips_imprecision_when_lineprecision_missing(tmp_out: Path) -> None:
    """Medium tier skips imprecision gate when lineprecision report is absent."""
    (tmp_out / 'mypy-reports' / 'lineprecision' / 'lineprecision.txt').unlink()
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert passed
    assert not any(r.get('gate') == 'Mypy imprecision (lineprecision)' for r in rows)


def test_mypy_medium_skips_density_when_any_exprs_missing(tmp_out: Path) -> None:
    """Medium tier skips any-density when any-exprs report is absent."""
    (tmp_out / 'mypy-reports' / 'anyexprs' / 'any-exprs.txt').unlink()
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert passed
    assert not any(r.get('gate') == 'Mypy any-expression density' for r in rows)


def test_mypy_medium_skips_zero_slocs_for_density(tmp_out: Path) -> None:
    """Low/Medium skip mypy density when cloc reports zero Python SLOC."""
    (tmp_out / 'cloc.json').write_text(
        json.dumps({'Python': {'code': 0, 'comment': 10}}),
        encoding='utf-8',
    )
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'Medium')
    assert passed
    assert not any(r.get('gate') == 'Mypy any-expression density' for r in rows)


def test_mypy_high_fails_zero_slocs_for_density(tmp_out: Path) -> None:
    """High strictness fails when SLOC is zero and density cannot be computed."""
    (tmp_out / 'cloc.json').write_text(
        json.dumps({'Python': {'code': 0, 'comment': 10}}),
        encoding='utf-8',
    )
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert not passed
    assert any('SLOC is 0' in str(r.get('actual', '')) for r in rows)


def test_consumer_thresholds_overlay_coverage(
    tmp_out: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A present profile supplies the coverage floor (PDO-THRESH-002)."""
    profile = tmp_path / 'profile.thresholds.yml'
    profile.write_text(
        '\n'.join(
            [
                'statement_coverage: 99',
                'branch_coverage: 99',
                'doc_coverage: 95',
                'max_cyclomatic_complexity: 8',
                'avg_cyclomatic_complexity: 5',
                'min_maintainability_index: 40',
                'avg_maintainability_index: 60',
            ]
        ),
        encoding='utf-8',
    )
    monkeypatch.setenv('CONSUMER_THRESHOLDS', str(profile))
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    _passed, rows = qg.evaluate(tmp_out, 'Low')
    line = next(r for r in rows if r.get('gate') == 'Coverage (line)')
    assert '99.0%' in str(line['required'])


def test_consumer_thresholds_missing_key_fails(tmp_path: Path) -> None:
    """A present file with a missing floor fails closed."""
    from scripts.org_thresholds import ThresholdError
    from scripts.quality_gates.config import apply_consumer_floors, resolve_thresholds

    profile = tmp_path / 'profile.thresholds.yml'
    profile.write_text('statement_coverage: 90\n', encoding='utf-8')
    base = resolve_thresholds('High', '')
    with pytest.raises(ThresholdError):
        apply_consumer_floors(base, profile)


def test_scripts_mode_skips_coverage(tmp_out: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A non-installable pyproject does not fail on missing coverage."""
    monkeypatch.setenv('PACKAGE_MODE', 'scripts')
    (tmp_out / 'coverage.json').unlink()
    (tmp_out / 'bandit.json').write_text(json.dumps({'results': []}), encoding='utf-8')
    passed, rows = qg.evaluate(tmp_out, 'High')
    assert any(r.get('gate') == 'Package mode' for r in rows)
    assert not any(r.get('gate') == 'Coverage (line)' for r in rows)
    assert passed or not any('line coverage' in str(r) for r in rows)


def test_high_tier_caps_kept_under_profile_overlay(tmp_path: Path) -> None:
    """The profile overlay keeps the tier's Any-density and vulnerability caps (PDO-CAP-001)."""
    from scripts.quality_gates.config import resolve_thresholds

    profile = tmp_path / 'profile.thresholds.yml'
    profile.write_text(
        '\n'.join(
            [
                'statement_coverage: 80',
                'branch_coverage: 80',
                'doc_coverage: 80',
                'max_cyclomatic_complexity: 12',
                'avg_cyclomatic_complexity: 6',
                'min_maintainability_index: 30',
                'avg_maintainability_index: 50',
            ]
        ),
        encoding='utf-8',
    )
    high = resolve_thresholds('High', str(profile))
    assert high.coverage.line_min == 80
    assert high.mypy_any_per_kloc_lt <= 1.0
    assert high.vuln_high_max == 0
