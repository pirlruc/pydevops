"""A run step before the checkout does not use the caller's working directory.

A job whose ``defaults.run.working-directory`` names a folder of the caller's
repository runs every ``run`` step there. Before ``actions/checkout`` that
folder does not exist, so the step fails to start unless it sets its own
``working-directory``. 4.0.0 shipped ``python-release.yml`` with such a step,
and every caller with a ``working_directory`` other than ``.`` failed
(CI-035).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github' / 'workflows'
CHECKOUT_ACTION = 'actions/checkout@'


def _early_run_steps(doc: dict[str, Any]) -> list[tuple[str, str]]:
    """List (job, step) for run steps before the first checkout that inherit the default."""
    found: list[tuple[str, str]] = []
    for job_name, job in (doc.get('jobs') or {}).items():
        default = ((job.get('defaults') or {}).get('run') or {}).get('working-directory')
        if not default or 'inputs.' not in str(default):
            continue
        for step in job.get('steps') or []:
            if str(step.get('uses', '')).startswith(CHECKOUT_ACTION):
                break
            if 'run' in step and 'working-directory' not in step:
                found.append((job_name, str(step.get('name', step.get('id', '?')))))
    return found


def test_jobs_with_caller_working_directory_exist() -> None:
    """The scan finds jobs to check, so the test checks something (CI-035)."""
    names = []
    for path in sorted(WORKFLOWS.glob('*.yml')):
        doc = yaml.safe_load(path.read_text(encoding='utf-8'))
        for job in (doc.get('jobs') or {}).values():
            default = ((job.get('defaults') or {}).get('run') or {}).get('working-directory')
            if default and 'inputs.' in str(default):
                names.append(path.name)
    assert 'python-release.yml' in names


def test_no_run_step_before_checkout_inherits_the_caller_directory() -> None:
    """Every run step before the checkout sets its own working directory."""
    offenders = []
    for path in sorted(WORKFLOWS.glob('*.yml')):
        doc = yaml.safe_load(path.read_text(encoding='utf-8'))
        offenders += [(path.name, *pair) for pair in _early_run_steps(doc)]
    assert offenders == []


def test_detects_the_4_0_0_shape() -> None:
    """A run step before the checkout without its own directory is reported."""
    doc = {
        'jobs': {
            'release': {
                'defaults': {'run': {'working-directory': '${{ inputs.working_directory }}'}},
                'steps': [
                    {'name': 'Resolve', 'run': 'true'},
                    {
                        'name': 'Pinned',
                        'run': 'true',
                        'working-directory': '${{ github.workspace }}',
                    },
                    {'uses': 'actions/checkout@abc'},
                    {'name': 'After', 'run': 'true'},
                ],
            }
        }
    }
    assert _early_run_steps(doc) == [('release', 'Resolve')]
