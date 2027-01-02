"""checkout_profile_submodule.sh (PDO-SCRIPTSFIT-001-T1, PDO-MUTPROFILE-001-T1)."""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'scripts' / 'checkout_profile_submodule.sh'
TOKEN = 'not-a-real-token'
HEADER = 'AUTHORIZATION: basic ' + base64.b64encode(f'x-access-token:{TOKEN}'.encode()).decode()
GIT_ENV = {
    'GIT_CONFIG_GLOBAL': os.devnull,
    'GIT_CONFIG_NOSYSTEM': '1',
    # Local submodules stand in for GitHub ones.
    'GIT_CONFIG_COUNT': '1',
    'GIT_CONFIG_KEY_0': 'protocol.file.allow',
    'GIT_CONFIG_VALUE_0': 'always',
}


def git(repo: Path, *args: str) -> None:
    """Run git in one temporary repository."""
    base = ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-C', str(repo)]
    env = {**os.environ, **GIT_ENV}
    subprocess.run([*base, *args], env=env, check=True, capture_output=True, timeout=60)


def commit(repo: Path, name: str) -> None:
    """Commit one file in a new or existing repository."""
    (repo / name).parent.mkdir(parents=True, exist_ok=True)
    (repo / name).write_text('mutation_score_min: 70\n', encoding='utf-8')
    git(repo, 'add', name)
    git(repo, 'commit', '-qm', name)


@pytest.fixture
def caller(tmp_path: Path) -> Path:
    """Return a clone whose docs/guardrails submodule is not checked out."""
    pack, origin, clone = (tmp_path / name for name in ('pack', 'origin', 'clone'))
    for repo in (pack, origin):
        repo.mkdir()
        git(repo, 'init', '-q')
    commit(pack, 'python/profile.thresholds.yml')
    commit(origin, 'app/code.py')
    git(origin, 'submodule', 'add', '-q', str(pack), 'docs/guardrails')
    git(origin, 'commit', '-qm', 'submodule')
    git(tmp_path, 'clone', '-q', str(origin), str(clone))
    return clone


def run(
    folder: Path, shim: Path, profile: str, token: str = TOKEN
) -> subprocess.CompletedProcess[str]:
    """Run the script in ``folder``, recording the header that git receives."""
    shim.mkdir(exist_ok=True)
    real = shutil.which('git')
    (shim / 'git').write_text(
        f'#!/bin/sh\n[ "$1" = submodule ] && env | grep ^GIT_CONFIG_VALUE_ >"{shim}/seen"\n'
        f'exec {real} "$@"\n',
        encoding='utf-8',
    )
    (shim / 'git').chmod(0o755)
    path = f'{shim}{os.pathsep}{os.environ["PATH"]}'
    env = {**os.environ, **GIT_ENV, 'PATH': path, 'GUARDRAILS_TOKEN': token, 'PROFILE': profile}
    return subprocess.run(
        ['bash', str(SCRIPT)],
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


PROFILE = 'docs/guardrails/python/profile.thresholds.yml'


@pytest.mark.parametrize(('folder', 'profile'), [('.', PROFILE), ('app', f'../{PROFILE}')])
def test_the_token_checks_out_the_profile_submodule(
    folder: str, profile: str, caller: Path
) -> None:
    """The submodule that holds the profile is checked out, and the token is not kept."""
    result = run(caller / folder, caller.parent / 'shim', profile)
    assert result.returncode == 0, result.stdout + result.stderr
    assert (caller / PROFILE).is_file()
    assert HEADER in (caller.parent / 'shim' / 'seen').read_text(encoding='utf-8')
    for config in (caller / '.git').rglob('config'):
        assert 'AUTHORIZATION' not in config.read_text(encoding='utf-8')
    assert TOKEN not in result.stdout + result.stderr


def test_without_a_token_nothing_changes(caller: Path) -> None:
    """A caller with no private submodule sees no change."""
    assert run(caller, caller.parent / 'shim', PROFILE, token='').returncode == 0
    assert not (caller / PROFILE).exists()


@pytest.mark.parametrize('profile', ['app/code.py', 'docs/guardrails/python/absent.yml'])
def test_it_fails_closed(profile: str, caller: Path) -> None:
    """A profile outside every submodule, or missing after the checkout, fails (CI-022)."""
    result = run(caller, caller.parent / 'shim', profile)
    assert result.returncode == 1
    assert '::error::CI-022' in result.stdout
