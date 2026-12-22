"""Test code is not authored code: vulture must not flag pytest fixtures (PY-QUAL-003)."""

from __future__ import annotations

import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'authored_modules.sh'


def _authored(folder: Path, exclude: Path | None = None) -> list[str]:
    args = ['bash', str(SCRIPT), str(folder)] + ([str(exclude)] if exclude else [])
    out = subprocess.run(args, check=True, capture_output=True, text=True).stdout
    return out.splitlines()


def test_conftest_and_test_files_are_not_authored(tmp_path: Path) -> None:
    """conftest.py, test_*.py and *_test.py are test code."""
    for name in ('tool.py', 'test_tool.py', 'tool_test.py', 'conftest.py'):
        (tmp_path / name).write_text('', encoding='utf-8')
    assert _authored(tmp_path) == [str(tmp_path / 'tool.py')]


def test_vendored_modules_are_left_out(tmp_path: Path) -> None:
    """A path in the exclude file is not authored."""
    for name in ('a.py', 'vendored.py'):
        (tmp_path / name).write_text('', encoding='utf-8')
    exclude = tmp_path / 'exclude.txt'
    exclude.write_text(f'{tmp_path / "vendored.py"}\n', encoding='utf-8')
    assert _authored(tmp_path, exclude) == [str(tmp_path / 'a.py')]
