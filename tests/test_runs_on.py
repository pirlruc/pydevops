"""A caller chooses the runner of every reusable Linux job (PDO-NJORD-001, CI-018)."""

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github' / 'workflows'
RUNS_ON = '${{ fromJSON(inputs.runs_on || \'"ubuntu-24.04"\') }}'
PASSED_ON = '${{ inputs.runs_on || \'"ubuntu-24.04"\' }}'
INPUT = {
    'description': 'JSON value for runs-on. Default is the hosted ubuntu-24.04 label.',
    'type': 'string',
    'default': '"ubuntu-24.04"',
}


def _reusable() -> dict[str, dict[Any, Any]]:
    parsed = {
        p.name: yaml.safe_load(p.read_text(encoding='utf-8')) for p in WORKFLOWS.glob('*.yml')
    }
    return {
        name: data
        for name, data in parsed.items()
        if isinstance(data[True], dict) and 'workflow_call' in data[True]
    }


def test_the_scan_finds_the_reusable_workflows() -> None:
    """The other tests check something (CI-035)."""
    assert {'python-quality.yml', 'python-release.yml', 'common-supply-chain.yml'} <= set(
        _reusable()
    )


def test_every_reusable_workflow_declares_the_input() -> None:
    """One name, one type, one default and one description, on each trigger."""
    for name, data in _reusable().items():
        for trigger in ('workflow_call', 'workflow_dispatch'):
            if trigger in data[True]:
                assert data[True][trigger]['inputs']['runs_on'] == INPUT, (name, trigger)


def test_every_job_reads_the_input() -> None:
    """A job names no literal runner, and a called workflow gets the value."""
    found = []
    for name, data in _reusable().items():
        for job, spec in data['jobs'].items():
            if 'uses' in spec:
                good = spec.get('with', {}).get('runs_on') == PASSED_ON
            else:
                good = spec['runs-on'] == RUNS_ON
            if not good:
                found.append(f'{name}:{job}')
    assert found == []
