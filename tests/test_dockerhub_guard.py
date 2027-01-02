"""Docker Hub stays on while its secrets exist, and is left out without them (REL-PUB-002).

The variable ``DOCKERHUB_PUBLISH`` set to ``false`` turns it off, with the same meaning as in
containerdevops 6.28.0.
"""

import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github' / 'workflows'
# Workflow, the job that uses Docker Hub, and the token secret that it needs.
CALLERS = [
    ('ci-python-image.yml', 'pipeline', 'DOCKERHUB_TOKEN'),
    ('hub-description.yml', 'ci-python', 'DOCKERHUB_DESCRIPTION_TOKEN'),
]
ON = "needs.settings.outputs.dockerhub == 'true'"


def _jobs(name: str) -> dict[str, Any]:
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding='utf-8'))['jobs'])


@pytest.mark.parametrize(('workflow', 'job', 'token'), CALLERS)
@pytest.mark.parametrize(
    ('turned_off', 'username', 'has_token', 'expected'),
    [
        ('false', 'true', 'true', 'true'),
        ('true', 'true', 'true', 'false'),
        ('false', 'false', 'true', 'false'),
        ('false', 'true', 'false', 'false'),
    ],
)
def test_the_decision(
    tmp_path: Path,
    workflow: str,
    job: str,
    token: str,
    turned_off: str,
    username: str,
    has_token: str,
    expected: str,
) -> None:
    """The step of the settings job, run as the workflow has it."""
    assert job in _jobs(workflow)
    step = _jobs(workflow)['settings']['steps'][0]
    assert step['env'] == {
        'TURNED_OFF': "${{ vars.DOCKERHUB_PUBLISH == 'false' }}",
        'HAS_USERNAME': "${{ secrets.DOCKERHUB_USERNAME != '' }}",
        'HAS_TOKEN': '${{ secrets.' + token + " != '' }}",
    }
    output = tmp_path / 'output'
    env = {
        'PATH': '/usr/bin:/bin',
        'GITHUB_OUTPUT': str(output),
        'TURNED_OFF': turned_off,
        'HAS_USERNAME': username,
        'HAS_TOKEN': has_token,
    }
    run = subprocess.run(
        ['bash', '-c', step['run']], env=env, capture_output=True, text=True, check=True
    )
    assert output.read_text(encoding='utf-8') == f'dockerhub={expected}\n'
    assert ('::notice::Docker Hub was skipped' in run.stdout) == (expected == 'false')


def test_the_publish_leaves_docker_hub_out() -> None:
    """An empty image name publishes to GHCR only; the run still happens."""
    job = _jobs('ci-python-image.yml')['pipeline']
    assert job['needs'] == 'settings'
    assert job['with']['dockerhub_image'] == f"${{{{ {ON} && 'pirlruc/ci-python' || '' }}}}"


def test_the_overview_push_is_skipped() -> None:
    """Without Docker Hub there is no Overview to push."""
    job = _jobs('hub-description.yml')['ci-python']
    assert job['needs'] == 'settings'
    assert job['if'] == ON
