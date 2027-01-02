"""What python_scripts_mutation.sh stages for mutmut (PDO-AUDIT22-001-T5, PDO-ALSOCOPY-001-T1)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / 'scripts' / 'python_scripts_mutation.sh'
# Record the staged tree, then report a perfect score.
MUTMUT = """#!/usr/bin/env bash
if [ "$1" = run ]; then
    find . -type f | sed 's#^\\./##' | sort >"${STAGED_LIST}"
    find . -type d | sed 's#^\\./##' | sort >"${STAGED_DIRS}"
    mkdir -p mutants
else
    printf '{"killed": 1, "survived": 0}' >mutants/mutmut-cicd-stats.json
fi
"""


def stage(caller: Path, files: list[str], also_copy: str = '') -> tuple[list[str], list[str]]:
    """Run the script on a caller tree; return the staged files and folders."""
    for name in files:
        (caller / name).parent.mkdir(parents=True, exist_ok=True)
        (caller / name).write_text('x = 1\n', encoding='utf-8')
    (caller / 'profile.yml').write_text('mutation_score_min: 70\n', encoding='utf-8')
    tools = caller / 'tools'
    tools.mkdir()
    (tools / 'mutmut').write_text(MUTMUT, encoding='utf-8')
    (tools / 'mutmut').chmod(0o755)
    path = os.pathsep.join([str(tools), str(Path(sys.executable).parent), os.environ['PATH']])
    env = {
        **os.environ,
        'PATH': path,
        'DEVOPS': str(ROOT),
        'PROFILE': 'profile.yml',
        'ALSO_COPY': also_copy,
        'STAGED_LIST': str(caller / 'staged.txt'),
        'STAGED_DIRS': str(caller / 'dirs.txt'),
    }
    result = subprocess.run(
        ['bash', str(SCRIPT)],
        cwd=caller,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    lists = (caller / name for name in ('staged.txt', 'dirs.txt'))
    staged, dirs = (item.read_text(encoding='utf-8').splitlines() for item in lists)
    return staged, dirs


def test_the_layout_is_kept_and_both_test_names_are_tests(tmp_path: Path) -> None:
    """Two modules of one name do not overwrite each other, and x_test.py is a test."""
    files = [
        'scripts/a/__init__.py',
        'scripts/a/cli.py',
        'scripts/b/__init__.py',
        'scripts/b/cli.py',
        'scripts/test_top.py',
        'scripts/x_test.py',
        'scripts/a/conftest.py',
    ]
    staged, _ = stage(tmp_path, files)
    assert sorted(name for name in staged if name.startswith(('src/', 'tests/'))) == [
        'src/a/__init__.py',
        'src/a/cli.py',
        'src/b/__init__.py',
        'src/b/cli.py',
        'tests/a/conftest.py',
        'tests/test_top.py',
        'tests/x_test.py',
    ]


def test_the_folder_of_each_also_copy_file_exists_in_mutants(tmp_path: Path) -> None:
    """mutmut 3.10 copies an also_copy file without making its folder."""
    files = ['scripts/m.py', 'scripts/test_m.py', 'data/deep/a.txt', 'top.txt', 'extra/b.txt']
    staged, dirs = stage(tmp_path, files, also_copy='data/deep/a.txt\ntop.txt\nextra\n')
    assert {'data/deep/a.txt', 'top.txt', 'extra/b.txt'} <= set(staged)
    assert 'mutants/data/deep' in dirs
