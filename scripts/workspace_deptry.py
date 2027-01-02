"""Run deptry in each project of a uv workspace and merge the reports (PDO-DES-01).

At a workspace root deptry has no one dependency list to compare with, so each
member is checked against its own. The merged report is written only when every
project gave one, so the gate fails closed (CI-035).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import tomllib
from collections.abc import Sequence
from pathlib import Path
from typing import Any


class WorkspaceError(Exception):
    """A project of the workspace gave no report."""


def _table(path: Path) -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding='utf-8'))


def _matched(root: Path, patterns: list[str]) -> set[Path]:
    return {found for pattern in patterns for found in root.glob(pattern)}


def _root_is_a_project(table: dict[str, Any]) -> bool:
    return 'project' in table and table.get('tool', {}).get('uv', {}).get('package') is not False


def projects(root: Path) -> list[str]:
    """Return the folders that deptry checks, relative to the workspace root.

    Args:
        root: Folder with the workspace ``pyproject.toml``.

    Returns:
        The members, and ``.`` when the root is a package itself.
    """
    table = _table(root / 'pyproject.toml')
    workspace = table.get('tool', {}).get('uv', {}).get('workspace', {})
    found = _matched(root, workspace.get('members', []))
    members = sorted(
        path.relative_to(root).as_posix()
        for path in found - _matched(root, workspace.get('exclude', []))
        if (path / 'pyproject.toml').is_file()
    )
    return ['.', *members] if _root_is_a_project(table) else members


def _located(row: dict[str, Any], project: str) -> dict[str, Any]:
    location = row.get('location', {})
    file = (Path(project) / str(location.get('file', ''))).as_posix()
    return {**row, 'location': {**location, 'file': file}}


def check_project(deptry: str, root: Path, project: str) -> list[dict[str, Any]]:
    """Run deptry in one project.

    Args:
        deptry: The deptry program.
        root: Workspace root.
        project: Project folder relative to the root.

    Returns:
        The findings, with file paths relative to the root.

    Raises:
        WorkspaceError: If deptry wrote no JSON report.
    """
    with tempfile.TemporaryDirectory() as work:
        report = Path(work) / 'deptry.json'
        command = [deptry, '.', '--json-output', str(report)]
        done = subprocess.run(
            command, cwd=root / project, capture_output=True, text=True, check=False
        )
        print(f'== {project}\n{done.stdout}{done.stderr}')
        try:
            rows = json.loads(report.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as exc:
            raise WorkspaceError(f'deptry gave no report in {project}') from exc
    return [_located(row, project) for row in rows]


def merged_findings(root: Path) -> list[dict[str, Any]]:
    """Run deptry in every project of the workspace.

    Args:
        root: Workspace root.

    Returns:
        All findings.

    Raises:
        WorkspaceError: If deptry is missing, there is no project, or one gave no report.
    """
    deptry = shutil.which('deptry')
    if deptry is None:
        raise WorkspaceError('deptry not installed')
    found = projects(root)
    if not found:
        raise WorkspaceError('no workspace member has a pyproject.toml')
    program = str(Path(deptry).resolve())
    return [row for project in found for row in check_project(program, root, project)]


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line.

    Args:
        argv: Arguments, or None to read ``sys.argv``.

    Returns:
        0 when the merged report was written, 1 otherwise.
    """
    parser = argparse.ArgumentParser(description='deptry over a uv workspace.')
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        rows = merged_findings(args.root)
    except (WorkspaceError, OSError, tomllib.TOMLDecodeError) as exc:
        print(f'workspace deptry failed: {exc}', file=sys.stderr)
        return 1
    args.output.write_text(json.dumps(rows), encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
