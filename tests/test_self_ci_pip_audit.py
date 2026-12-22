"""The self-CI pip-audit step fails on any finding (PY-SEC-004, PDO-GATEREAD-001).

pip-audit JSON carries no severity, so every finding is ``unknown``. A step that
fails only on medium, high, or critical never fails.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

WORKFLOW = Path(__file__).resolve().parents[1] / '.github' / 'workflows' / 'devops-ci.yml'


def _summary_script() -> str:
    wf = yaml.safe_load(WORKFLOW.read_text(encoding='utf-8'))
    for job in wf['jobs'].values():
        for step in job.get('steps', []):
            if step.get('id') == 'pip_audit':
                run = str(step['run'])
                return run.split("<< 'PY'", 1)[1].split('\n', 1)[1].rsplit('\nPY', 1)[0]
    raise AssertionError('no pip_audit step')


def _run(tmp_path: Path, payload: object, rc: str = '0') -> subprocess.CompletedProcess[str]:
    (tmp_path / '_ci_summary').mkdir()
    (tmp_path / '_ci_summary' / 'pip_audit.json').write_text(json.dumps(payload), encoding='utf-8')
    return subprocess.run(
        [sys.executable, '-I', '-c', _summary_script()],
        check=False,
        capture_output=True,
        text=True,
        cwd=tmp_path,
        env={'PIP_AUDIT_RC': rc},
    )


def test_a_finding_without_severity_fails(tmp_path: Path) -> None:
    """One vulnerability fails, whatever its (absent) severity."""
    payload = {
        'dependencies': [
            {'name': 'x', 'version': '1', 'vulns': [{'id': 'GHSA-1', 'fix_versions': ['2']}]}
        ]
    }
    result = _run(tmp_path, payload, rc='1')
    assert result.returncode == 1
    assert 'PIP-AUDIT SUMMARY: total=1' in result.stdout
    assert 'package=x@1 vuln=GHSA-1' in result.stdout
    assert 'FAIL' in result.stderr


@pytest.mark.parametrize(
    'payload',
    [{'dependencies': []}, {'dependencies': [{'name': 'x', 'version': '1', 'vulns': []}]}],
)
def test_no_finding_passes(tmp_path: Path, payload: object) -> None:
    """A clean audit passes."""
    result = _run(tmp_path, payload)
    assert result.returncode == 0, result.stderr
    assert 'PIP-AUDIT FINDINGS: none' in result.stdout
