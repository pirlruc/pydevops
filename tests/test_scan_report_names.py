"""Scan reports carry the names that the findings upload reads (CMN-SCANUPLOAD-002).

commondevops ``scripts/upload_scans.py`` picks the parser by file name: ``pip-audit.json`` or
``pip_audit.json``, ``bandit.json``, ``semgrep.json``, ``gitleaks.json``, ``grype.json``, and a
CycloneDX SBOM ending in ``-cdx.json``.
"""

import os
import stat
import subprocess
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
SHIELD = ROOT / '.github' / 'actions' / 'qa-secrets-sast' / 'action.yml'
SCRIPTS_WORKFLOW = ROOT / '.github' / 'workflows' / 'python-scripts.yml'


def _stub(path: Path, body: str) -> None:
    path.write_text(f'#!/bin/sh\n{body}\n', encoding='utf-8')
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def test_the_sbom_has_a_cyclonedx_name(tmp_path: Path) -> None:
    """syft writes sbom-cdx.json and grype reads that file."""
    (tmp_path / 'app').mkdir()
    _stub(tmp_path / 'syft', f'printf "%s\\n" "$*" >> "{tmp_path}/syft.args"; : > "${{4#*=}}"')
    _stub(tmp_path / 'grype', f'printf "%s\\n" "$1" > "{tmp_path}/grype.args"')
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{tmp_path}:/usr/bin:/bin',
            'APP_DIR': str(tmp_path / 'app'),
            'QUALITY_OUTPUT_DIR': str(tmp_path / 'out'),
            'QUALITY_PHASES': 'security',
            'STRICTNESS_LEVEL': 'Low',
        }
    )
    script = ROOT / 'scripts' / 'ci_run_quality.sh'
    subprocess.run(['/bin/bash', str(script)], check=True, capture_output=True, env=env)
    assert f'cyclonedx-json={tmp_path}/out/sbom-cdx.json' in (tmp_path / 'syft.args').read_text()
    assert (tmp_path / 'grype.args').read_text().strip() == f'sbom:{tmp_path}/out/sbom-cdx.json'


def test_the_shield_writes_semgrep_json_next_to_the_sarif() -> None:
    """The upload has no SARIF name for Semgrep."""
    steps = yaml.safe_load(SHIELD.read_text(encoding='utf-8'))['runs']['steps']
    scan = next(s['run'] for s in steps if 'semgrep scan' in s.get('run', ''))
    assert '--json-output="$OUT/semgrep.json"' in scan
    assert '--sarif --output "$OUT/semgrep.sarif"' in scan


def _scripts_steps() -> dict[str, dict[str, Any]]:
    job = yaml.safe_load(SCRIPTS_WORKFLOW.read_text(encoding='utf-8'))['jobs']['gates']
    return {str(step['name']): step for step in job['steps']}


def test_each_audited_lock_writes_a_pip_audit_report(tmp_path: Path) -> None:
    """One report per lock, and a finding still fails the step."""
    _stub(
        tmp_path / 'pip-audit',
        'out=""\nwhile [ $# -gt 0 ]; do [ "$1" = --output ] && out=$2; shift; done\n'
        'echo \'{"dependencies":[]}\' > "$out"\nexit 1',
    )
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{tmp_path}:/usr/bin:/bin',
            'LOCKS': 'a.txt\nb.txt\n',
            'REPORTS': str(tmp_path / 'reports'),
        }
    )
    step = _scripts_steps()['Audit every lock']
    result = subprocess.run(
        ['/bin/bash', '-c', step['run']], check=False, capture_output=True, env=env, cwd=tmp_path
    )
    assert result.returncode == 1
    found = sorted(p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob('pip-audit.json'))
    assert found == ['reports/lock-1/pip-audit.json', 'reports/lock-2/pip-audit.json']


def test_the_flat_script_reports_are_uploaded() -> None:
    """The gates write bandit.json, and the job uploads the report folder."""
    steps = _scripts_steps()
    assert steps['Run the gates']['env']['BANDIT_REPORT'].endswith('/scan-reports/bandit.json')
    assert steps['Audit every lock']['env']['REPORTS'].endswith('/scan-reports')
    upload = steps['Upload the scan reports']
    assert upload['if'] == 'always()'
    assert upload['with']['path'] == '${{ runner.temp }}/scan-reports'
    gates = (ROOT / 'scripts' / 'python_scripts_gates.sh').read_text(encoding='utf-8')
    assert '--format json --output "${BANDIT_REPORT}"' in gates
