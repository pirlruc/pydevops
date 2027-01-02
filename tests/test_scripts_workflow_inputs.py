"""More lint folders, the audit switch and the profile submodule of python-scripts.yml
(PDO-SCRIPTSFIT-001), and the same submodule step of python-mutation.yml (PDO-MUTPROFILE-001).
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
GATES = ROOT / 'scripts' / 'python_scripts_gates.sh'
STUBS = ('mypy', 'interrogate', 'pydoclint', 'vulture', 'deptry', 'bandit', 'radon', 'python')


def workflow(name: str) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """Return the call block of a workflow and the steps of its one job, by name."""
    doc = yaml.safe_load((ROOT / '.github' / 'workflows' / name).read_text(encoding='utf-8'))
    (job,) = doc['jobs'].values()
    return doc[True]['workflow_call'], {step['name']: step for step in job['steps']}


def gates(caller: Path, lint_folders: str) -> subprocess.CompletedProcess[str]:
    """Run the gates with the real ruff on a caller whose tests/ has a lint error."""
    for name, text in {
        'scripts/a.py': 'X = 1\n',
        'tests/test_a.py': 'import os\n',
        'profile.yml': 'x: 1\n',
    }.items():
        (caller / name).parent.mkdir(exist_ok=True)
        (caller / name).write_text(text, encoding='utf-8')
    tools = caller / 'tools'
    tools.mkdir()
    for name in STUBS:
        (tools / name).write_text('#!/bin/sh\necho 95\n', encoding='utf-8')
        (tools / name).chmod(0o755)
    ruff = shutil.which('ruff', path=str(Path(sys.executable).parent)) or shutil.which('ruff')
    assert ruff
    (tools / 'ruff').symlink_to(ruff)
    env = {
        **os.environ,
        'PATH': f'{tools}:/usr/bin:/bin',
        'DEVOPS': str(ROOT),
        'PROFILE': 'profile.yml',
        'LINT_FOLDERS': lint_folders,
    }
    return subprocess.run(
        ['bash', str(GATES)],
        cwd=caller,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


@pytest.mark.parametrize(
    ('folders', 'code'), [('', 0), ('tests', 1), ('./tests/\n', 1), ('absent', 1)]
)
def test_ruff_reads_each_named_folder(folders: str, code: int, tmp_path: Path) -> None:
    """A lint error in tests/ fails only when tests/ is named; a missing folder fails."""
    result = gates(tmp_path, folders)
    assert result.returncode == code, result.stdout + result.stderr


def test_the_audit_is_off_in_gates_mode_unless_asked() -> None:
    """The switch adds the audit of every lock to the gates mode."""
    call, steps = workflow('python-scripts.yml')
    assert call['inputs']['audit']['default'] is False
    assert steps['Audit every lock']['if'] == "inputs.mode == 'scheduled' || inputs.audit"
    assert steps['Run the gates']['env']['LINT_FOLDERS'] == '${{ inputs.lint_folders }}'


@pytest.mark.parametrize('name', ['python-scripts.yml', 'python-mutation.yml'])
def test_only_the_submodule_step_holds_the_guardrails_token(name: str) -> None:
    """The secret is optional, and no step that runs caller code sees it (CI-025)."""
    call, steps = workflow(name)
    assert call['secrets']['guardrails_token']['required'] is False
    holders = [title for title, step in steps.items() if 'guardrails_token' in str(step)]
    assert holders == ['Check out the profile submodule']
    assert 'checkout_profile_submodule.sh' in steps[holders[0]]['run']
