"""The self-repository guard names no owner (PDO-NJORD-001, CI-034)."""

import os
import subprocess
from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github' / 'workflows'


def _guards() -> dict[str, dict[str, Any]]:
    """Map each workflow with a DevOps coordinate step to that step."""
    found = {}
    for path in sorted(WORKFLOWS.glob('*.yml')):
        for job in yaml.safe_load(path.read_text(encoding='utf-8'))['jobs'].values():
            for step in job.get('steps', []):
                if '>>> devops_ref guard' in step.get('run', ''):
                    found[path.name] = step
    return found


def _resolve(step: dict[str, Any], caller: str, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env.update(
        {
            'INPUT_DEVOPS_REPO': '',
            'INPUT_DEVOPS_REF': '',
            'INPUT_CONTAINER_USER': '1001',
            'INPUT_PYTHON_VERSION': '3.13',
            'INPUT_PYTHON_VERSIONS': '["3.13"]',
            'GITHUB_REPOSITORY': caller,
            'GITHUB_SHA': 'a' * 40,
            'GITHUB_OUTPUT': str(tmp_path / 'out'),
            'JOB': '{"workflow_repository": "NewOwner/pydevops"}',
        }
    )
    return subprocess.run(
        ['/bin/bash', '-c', step['run']], check=False, capture_output=True, text=True, env=env
    )


def test_every_guard_reads_the_job_context() -> None:
    """The five reusables that check out this repository get the owner from the run."""
    guards = _guards()
    assert set(guards) == {
        'python-mutation.yml',
        'python-package.yml',
        'python-quality.yml',
        'python-release.yml',
        'python-scripts.yml',
    }
    for name, step in guards.items():
        assert step['env']['JOB'] == '${{ toJSON(job) }}', name
        assert 'pirlruc' not in step['run'], name


def test_this_repository_resolves_itself_under_another_owner(tmp_path: Path) -> None:
    """A run of the repository that holds the workflow needs no inputs."""
    for name, step in _guards().items():
        (tmp_path / 'out').write_text('', encoding='utf-8')
        result = _resolve(step, 'NewOwner/pydevops', tmp_path)
        assert result.returncode == 0, (name, result.stdout, result.stderr)
        assert 'repository=NewOwner/pydevops' in (tmp_path / 'out').read_text(encoding='utf-8')


def test_another_repository_must_pass_the_inputs(tmp_path: Path) -> None:
    """Any other caller names the DevOps repository and ref."""
    for name, step in _guards().items():
        assert _resolve(step, 'someone/app', tmp_path).returncode != 0, name
