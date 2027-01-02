"""deptry runs in each member of a uv workspace (PDO-DES-01, PY-QUAL-003)."""

import json
import runpy
import sys
from pathlib import Path

import pytest

from scripts import workspace_deptry as wd

# Writes one finding that names the folder it ran in; fails in a folder called broken.
DEPTRY_STUB = """#!/bin/sh
here=$(basename "$PWD")
[ "$here" = broken ] && exit 1
printf '[{"module":"%s","location":{"file":"src/x.py","line":1}}]' "$here" > "$3"
exit 1
"""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def _workspace(root: Path, members: list[str], head: str = '') -> None:
    listed = '[tool.uv.workspace]\nmembers = ["libs/*"]\nexclude = ["libs/skip"]\n'
    _write(root / 'pyproject.toml', head + listed)
    for member in members:
        _write(root / 'libs' / member / 'pyproject.toml', f'[project]\nname = "{member}"\n')


@pytest.fixture(autouse=True)
def stub_deptry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Put a deptry recorder first on PATH."""
    stub = tmp_path / 'bin' / 'deptry'
    _write(stub, DEPTRY_STUB)
    stub.chmod(0o755)
    monkeypatch.setenv('PATH', f'{tmp_path / "bin"}:/usr/bin:/bin')


def test_members_follow_the_globs_and_the_excludes(tmp_path: Path) -> None:
    """An excluded folder and a folder without pyproject.toml are no members."""
    _workspace(tmp_path, ['a', 'b', 'skip'])
    (tmp_path / 'libs' / 'notes').mkdir()
    assert wd.projects(tmp_path) == ['libs/a', 'libs/b']


def test_a_root_package_is_checked_too(tmp_path: Path) -> None:
    """A root with [project] that uv packages is a project of its own."""
    _workspace(tmp_path, ['a'], head='[project]\nname = "root"\n')
    assert wd.projects(tmp_path) == ['.', 'libs/a']


def test_a_virtual_root_is_left_out(tmp_path: Path) -> None:
    """`package = false` has no code of its own to check."""
    _workspace(tmp_path, ['a'], head='[project]\nname = "root"\n[tool.uv]\npackage = false\n')
    assert wd.projects(tmp_path) == ['libs/a']


def test_reports_are_merged_with_member_paths(tmp_path: Path) -> None:
    """Each finding names its file from the workspace root."""
    _workspace(tmp_path, ['a', 'b'])
    output = tmp_path / 'deptry.json'
    assert wd.main(['--root', str(tmp_path), '--output', str(output)]) == 0
    rows = json.loads(output.read_text(encoding='utf-8'))
    assert [(r['module'], r['location']['file']) for r in rows] == [
        ('a', 'libs/a/src/x.py'),
        ('b', 'libs/b/src/x.py'),
    ]


def test_a_member_without_a_report_writes_none(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing report fails the gate instead of passing on the others (CI-035)."""
    _workspace(tmp_path, ['a', 'broken'])
    output = tmp_path / 'deptry.json'
    assert wd.main(['--root', str(tmp_path), '--output', str(output)]) == 1
    assert not output.exists()
    assert 'libs/broken' in capsys.readouterr().err


def test_no_member_writes_none(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A uv_workspace run that finds no project is an error (CI-035)."""
    _write(tmp_path / 'pyproject.toml', '[tool.uv.workspace]\nmembers = []\n')
    output = tmp_path / 'deptry.json'
    assert wd.main(['--root', str(tmp_path), '--output', str(output)]) == 1
    assert 'no workspace member' in capsys.readouterr().err


def test_without_deptry_writes_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A missing tool fails closed."""
    _workspace(tmp_path, ['a'])
    monkeypatch.setenv('PATH', str(tmp_path / 'empty'))
    output = tmp_path / 'deptry.json'
    assert wd.main(['--root', str(tmp_path), '--output', str(output)]) == 1
    assert 'deptry not installed' in capsys.readouterr().err


def test_module_entry_point(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The script runs as a program, as the security phase calls it."""
    _workspace(tmp_path, ['a'])
    output = tmp_path / 'deptry.json'
    argv = ['workspace_deptry.py', '--root', str(tmp_path), '--output', str(output)]
    monkeypatch.setattr(sys, 'argv', argv)
    with pytest.raises(SystemExit) as done:
        runpy.run_path(str(Path(wd.__file__)), run_name='__main__')
    assert done.value.code == 0
    assert output.is_file()
