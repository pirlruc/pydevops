"""check-submodule-pins.sh checks every submodule, .github/scaffold included (PDO-AUDIT22-001-T2)."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / 'scripts' / 'check-submodule-pins.sh'
PINNED = {'docs/guardrails': '1' * 40, '.github/scaffold': '2' * 40}


def git(repo: Path, *args: str) -> None:
    """Run git in the temporary repository."""
    env = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
    base = ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.invalid', '-C', str(repo)]
    subprocess.run([*base, *args], env=env, check=True, capture_output=True, timeout=60)


def repository(repo: Path, links: dict[str, str]) -> Path:
    """Commit the given gitlinks, with pins for the expected ones."""
    git(repo, 'init', '-q')
    (repo / '.github').mkdir()
    modules = ''.join(
        f'[submodule "{path}"]\n\tpath = {path}\n\turl = ./{path}\n' for path in links
    )
    (repo / '.gitmodules').write_text(modules, encoding='utf-8')
    pins = ''.join(f'{path} 1.0.0 {sha}\n' for path, sha in PINNED.items())
    (repo / '.github' / 'submodule-pins.txt').write_text(pins, encoding='utf-8')
    git(repo, 'add', '.gitmodules', '.github')
    for path, sha in links.items():
        git(repo, 'update-index', '--add', '--cacheinfo', f'160000,{sha},{path}')
    git(repo, 'commit', '-qm', 'links')
    return repo


@pytest.mark.parametrize(('scaffold', 'code'), [('2' * 40, 0), ('3' * 40, 1)])
def test_a_moved_scaffold_gitlink_fails(scaffold: str, code: int, tmp_path: Path) -> None:
    """The scaffold pin is checked like the guardrails pin."""
    repo = repository(tmp_path, {**PINNED, '.github/scaffold': scaffold})
    result = subprocess.run(
        ['sh', str(SCRIPT)],
        env={**os.environ, 'CONSUMING_REPO_ROOT': str(repo)},
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == code, result.stderr
    assert '.github/scaffold' in result.stdout + result.stderr
