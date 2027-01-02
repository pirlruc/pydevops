"""One job runs ruff, and a uv workspace reaches deptry and the mutation sync (PDO-DES-01)."""

import os
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOWS = ROOT / '.github' / 'workflows'
ACTION = ROOT / '.github' / 'actions' / 'qa-app-install-and-ruff' / 'action.yml'


def _yaml(path: Path) -> dict[Any, Any]:
    return dict(yaml.safe_load(path.read_text(encoding='utf-8')))


def test_only_the_static_job_runs_ruff() -> None:
    """The other two jobs install the application and skip ruff."""
    runs = {
        name
        for name, job in _yaml(WORKFLOWS / 'python-quality.yml')['jobs'].items()
        for step in job.get('steps', [])
        if str(step.get('uses', '')).endswith('qa-app-install-and-ruff')
        and step['with'].get('run-ruff', 'true') != 'false'
    }
    assert runs == {'quality-static'}
    steps = _yaml(ACTION)['runs']['steps']
    ruff = [s for s in steps if 'ruff ' in s.get('run', '')]
    assert ruff and all(s.get('if') == "inputs.run-ruff == 'true'" for s in ruff)


def test_mutation_syncs_every_member_of_a_workspace(tmp_path: Path) -> None:
    """uv_workspace adds --all-packages to the locked sync."""
    job = _yaml(WORKFLOWS / 'python-mutation.yml')['jobs']['mutation']
    step = next(s for s in job['steps'] if s.get('name') == 'Sync the project from its lock')
    uv = tmp_path / 'uv'
    uv.write_text(f'#!/bin/sh\nprintf \'%s\\n\' "$*" > "{tmp_path}/args"\n', encoding='utf-8')
    uv.chmod(uv.stat().st_mode | stat.S_IXUSR)
    for value, expected in (('true', True), ('false', False)):
        env = os.environ.copy()
        env.update({'PATH': f'{tmp_path}:/usr/bin:/bin', 'UV_WORKSPACE_SYNC': value})
        subprocess.run(['/bin/bash', '-c', step['run']], check=True, env=env)
        assert ('--all-packages' in (tmp_path / 'args').read_text(encoding='utf-8')) is expected


def _deptry_args(tmp_path: Path, **extra: str) -> str:
    app = tmp_path / 'app'
    (app / 'libs' / 'sub').mkdir(parents=True, exist_ok=True)
    (app / 'libs' / 'sub' / '.git').write_text('gitdir: x\n', encoding='utf-8')
    (app / 'pyproject.toml').write_text('[tool.uv.workspace]\nmembers = ["m"]\n', encoding='utf-8')
    (app / 'm').mkdir(exist_ok=True)
    (app / 'm' / 'pyproject.toml').write_text('[project]\nname = "m"\n', encoding='utf-8')
    stub = tmp_path / 'deptry'
    stub.write_text(
        f'#!/bin/sh\nprintf \'%s %s\\n\' "$PWD" "$*" >> "{tmp_path}/deptry.args"\n'
        'printf "[]" > "$3"\n',
        encoding='utf-8',
    )
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    python = tmp_path / 'python3'
    if not python.exists():
        python.symlink_to(Path(sys.executable))
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{tmp_path}:/usr/bin:/bin',
            'APP_DIR': str(app),
            'QUALITY_OUTPUT_DIR': str(tmp_path / 'out'),
            'QUALITY_PHASES': 'security',
            'STRICTNESS_LEVEL': 'Low',
            **extra,
        }
    )
    subprocess.run(
        ['/bin/bash', str(ROOT / 'scripts' / 'ci_run_quality.sh')],
        check=True,
        capture_output=True,
        env=env,
    )
    assert (tmp_path / 'out' / 'deptry.json').read_text(encoding='utf-8') == '[]'
    return (tmp_path / 'deptry.args').read_text(encoding='utf-8')


def test_deptry_runs_in_the_members_of_a_workspace(tmp_path: Path) -> None:
    """The phase runs deptry in the member folder, not at the package-less root."""
    assert _deptry_args(tmp_path, QUALITY_UV_WORKSPACE='true').startswith(f'{tmp_path}/app/m . ')


def test_deptry_leaves_submodules_out(tmp_path: Path) -> None:
    """A single project excludes the trees from deptry too."""
    args = _deptry_args(tmp_path)
    assert args.startswith(f'{tmp_path}/app . ')
    assert '--extend-exclude ^(\\./)?libs/sub(/|$)' in args
    workflow = _yaml(WORKFLOWS / 'python-quality.yml')
    assert workflow['env']['QUALITY_UV_WORKSPACE'] == '${{ inputs.uv_workspace }}'
