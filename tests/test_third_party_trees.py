"""The static tools leave dependency, build and submodule trees out (PDO-BUG-02)."""

import os
import stat
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'ci_run_quality.sh'
TREES_SCRIPT = ROOT / 'scripts' / 'third_party_trees.sh'
RUFF_ACTION = ROOT / '.github' / 'actions' / 'qa-app-install-and-ruff' / 'action.yml'

TREES = ['.venv', 'build', 'docs/guardrails', 'envs/tool', 'libs/sub']
TOOLS = [
    'cloc',
    'interrogate',
    'jscpd',
    'mypy',
    'pydoclint',
    'pylint',
    'radon',
    'bandit',
    'vulture',
]


def _project(app: Path) -> None:
    """Write one authored module and one tree of each kind that is not authored."""
    (app / 'src').mkdir(parents=True)
    (app / 'src' / 'core.py').write_text('"""Own."""\n', encoding='utf-8')
    for tree in [*TREES, 'node_modules/left-pad']:
        (app / tree).mkdir(parents=True)
    (app / '.venv' / 'pyvenv.cfg').write_text('home = /usr\n', encoding='utf-8')
    (app / 'envs' / 'tool' / 'pyvenv.cfg').write_text('home = /usr\n', encoding='utf-8')
    (app / 'libs' / 'sub' / '.git').write_text('gitdir: elsewhere\n', encoding='utf-8')


def _stubs(app: Path, bindir: Path) -> None:
    """Put a recorder in place of each static tool."""
    bindir.mkdir()
    for tool in TOOLS:
        stub = bindir / tool
        stub.write_text(
            f'#!/bin/sh\nprintf \'%s\\n\' "$*" >> "{app}/{tool}.args"\n', encoding='utf-8'
        )
        stub.chmod(stub.stat().st_mode | stat.S_IXUSR)


def _arguments(tmp_path: Path) -> dict[str, str]:
    app = tmp_path / 'app'
    _project(app)
    _stubs(app, tmp_path / 'bin')
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{tmp_path / "bin"}:/usr/bin:/bin',
            'APP_DIR': str(app),
            'QUALITY_OUTPUT_DIR': str(tmp_path / 'out'),
            'QUALITY_PHASES': 'static,security',
            'STRICTNESS_LEVEL': 'Low',
            'SKIP_RUFF_IN_BUNDLE': '1',
            'VULTURE_DEPTRY_GATE': 'true',
            'DEVOPS_DIR': str(tmp_path / 'devops'),
        }
    )
    subprocess.run(['/bin/bash', str(SCRIPT)], check=True, capture_output=True, env=env)
    return {tool: (app / f'{tool}.args').read_text(encoding='utf-8') for tool in TOOLS}


def test_tree_list_names_each_kind_and_no_authored_folder(tmp_path: Path) -> None:
    """A virtual environment, build output, the guardrails pack and a submodule are listed."""
    _project(tmp_path)
    listed = subprocess.run(
        ['/bin/bash', str(TREES_SCRIPT), str(tmp_path)], check=True, capture_output=True, text=True
    ).stdout.split()
    assert listed == ['.venv', 'build', 'docs/guardrails', 'envs/tool', 'libs/sub', 'node_modules']


def test_every_static_tool_leaves_the_trees_out(tmp_path: Path) -> None:
    """Each tool gets an exclusion for each tree, in its own syntax."""
    args = _arguments(tmp_path)
    app = tmp_path / 'app'
    for tree in ['build', 'docs/guardrails', 'envs/tool', 'libs/sub']:
        pattern = f'^(\\./)?{tree}(/|$)'
        for tool in ('cloc', 'mypy', 'pydoclint', 'pylint'):
            assert pattern in args[tool], (tool, tree)
        assert f'-e {tree} ' in f'{args["interrogate"]} ', tree
        assert f',{tree}/**,' in args['jscpd'], tree
        assert f',{tree}/*,' in args['radon'], tree
        assert f',./{tree}' in args['bandit'], tree
        assert f',{app}/{tree}/*' in args['vulture'], tree


def test_jscpd_gets_one_ignore_list(tmp_path: Path) -> None:
    """jscpd keeps only the last --ignore, so every pattern is in one."""
    jscpd = _arguments(tmp_path)['jscpd']
    assert jscpd.count('--ignore') == 1
    assert '**/.devops/**' in jscpd
    assert '.venv/**' in jscpd


def test_ruff_action_leaves_the_trees_out(tmp_path: Path) -> None:
    """The ruff step of the composite excludes the same trees."""
    action = yaml.safe_load(RUFF_ACTION.read_text(encoding='utf-8'))
    script = next(s['run'] for s in action['runs']['steps'] if 'GENERATED' in s.get('env', {}))
    app = tmp_path / 'app'
    _project(app)
    _stubs(app, tmp_path / 'bin')
    ruff = tmp_path / 'bin' / 'ruff'
    ruff.write_text(f'#!/bin/sh\nprintf \'%s\\n\' "$*" >> "{app}/ruff.args"\n', encoding='utf-8')
    ruff.chmod(ruff.stat().st_mode | stat.S_IXUSR)
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{tmp_path / "bin"}:/usr/bin:/bin',
            'HOME': str(tmp_path),
            'WS': str(tmp_path),
            'WD': 'app',
            'OUT': str(tmp_path),
            'TMP': str(tmp_path),
            'GENERATED': '',
            'GITHUB_ACTION_PATH': str(RUFF_ACTION.parent),
        }
    )
    subprocess.run(['/bin/bash', '-c', script], check=True, capture_output=True, env=env)
    for line in (app / 'ruff.args').read_text(encoding='utf-8').splitlines():
        for tree in TREES:
            assert f'--exclude {tree}' in line, (line, tree)
