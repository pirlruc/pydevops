"""Job containers run without root, and the shield downloads nothing (PDO-SEC-01)."""

import os
import subprocess
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / '.github' / 'workflows' / 'python-quality.yml'
SHIELD = ROOT / '.github' / 'actions' / 'qa-secrets-sast' / 'action.yml'
AS_RUNNER = "--user ${{ inputs.container_user || '1001:1001' }}"


def _workflow() -> dict[Any, Any]:
    return dict(yaml.safe_load(WORKFLOW.read_text(encoding='utf-8')))


def _options() -> dict[str, str]:
    return {
        name: str(job['container'].get('options', ''))
        for name, job in _workflow()['jobs'].items()
        if 'container' in job
    }


def test_container_jobs_run_as_the_runner_user() -> None:
    """Every container job names the runner uid; root is not a default."""
    options = _options()
    assert set(options) == {
        'quality-shield',
        'quality-static',
        'quality-supply-chain',
        'quality-test',
    }
    for name in ('quality-shield', 'quality-static', 'quality-supply-chain'):
        assert AS_RUNNER in options[name], name
        assert 'root' not in options[name], name


def test_only_the_compose_test_job_is_root() -> None:
    """Root is for the Docker socket, which a caller asks for with test_compose_file."""
    options = _options()['quality-test']
    assert (
        "--user ${{ inputs.test_compose_file != '' && 'root' || inputs.container_user || '1001:1001' }}"
        in options
    )


def _check_user(value: str, tmp_path: Path) -> int:
    step = _workflow()['jobs']['devops-coordinates']['steps'][0]
    assert step['env']['INPUT_CONTAINER_USER'] == "${{ inputs.container_user || '1001:1001' }}"
    env = os.environ.copy()
    env.update(
        {
            'INPUT_CONTAINER_USER': value,
            'INPUT_DEVOPS_REPO': 'o/r',
            'INPUT_DEVOPS_REF': 'a' * 40,
            'INPUT_PYTHON_VERSION': '3.13',
            'INPUT_PYTHON_VERSIONS': '["3.13"]',
            'JOB': '{}',
            'GITHUB_REPOSITORY': 'o/caller',
            'GITHUB_SHA': 'b' * 40,
            'GITHUB_OUTPUT': str(tmp_path / 'out'),
        }
    )
    run = ['/bin/bash', '-c', step['run']]
    return subprocess.run(run, check=False, capture_output=True, env=env).returncode


def test_container_user_must_not_be_root(tmp_path: Path) -> None:
    """The input takes a numeric uid other than 0 (CI-035)."""
    assert _check_user('1001', tmp_path) == 0
    assert _check_user('1001:121', tmp_path) == 0
    for value in ('0', 'root', '0:0', '1001 --privileged'):
        assert _check_user(value, tmp_path) != 0, value


def test_the_shield_installs_and_downloads_nothing() -> None:
    """ci-lint ships gitleaks; an unpinned-path download or apt install is not a fallback."""
    script = '\n'.join(
        str(step.get('run', ''))
        for step in yaml.safe_load(SHIELD.read_text(encoding='utf-8'))['runs']['steps']
    )
    for word in ('curl ', 'apt-get', 'sudo '):
        assert word not in script, word
    assert 'command -v gitleaks' in script


def test_every_download_is_https_and_bounded() -> None:
    """curl in the reusable quality workflow has an HTTP failure, https only and a time limit."""
    text = WORKFLOW.read_text(encoding='utf-8').replace('\\\n', ' ')
    calls = [line for line in text.splitlines() if line.strip().startswith('curl ')]
    assert calls
    for line in calls:
        for flag in ('-fsSL', "--proto '=https'", '--max-time', '--retry'):
            assert flag in line, (flag, line)
