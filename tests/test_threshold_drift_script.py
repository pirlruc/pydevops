"""check-threshold-drift.sh sees block lists and quoted '#' (PDO-AUDIT22-001-T6)."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parent.parent / 'scripts' / 'check-threshold-drift.sh'
PACKS = ('python', 'ci', 'supply-chain')


def drift(root: Path, upstream: str, vendored: str) -> int:
    """Run a copy of the script on one pair of profiles for every pack."""
    (root / 'scripts').mkdir()
    shutil.copy(SCRIPT, root / 'scripts')
    for pack in PACKS:
        folder = root / 'docs' / 'guardrails' / pack
        folder.mkdir(parents=True)
        (folder / 'profile.thresholds.yml').write_text(upstream, encoding='utf-8')
        (root / 'scripts' / f'{pack}.profile.thresholds.yml').write_text(vendored, encoding='utf-8')
    command = ['sh', str(root / 'scripts' / SCRIPT.name)]
    return subprocess.run(command, capture_output=True, timeout=60, check=False).returncode


@pytest.mark.parametrize(
    ('upstream', 'vendored'),
    [
        ('deny:\n  - AGPL-3.0\n', 'deny:\n  - MIT\n'),
        ('deny:\n- AGPL-3.0\n', 'deny:\n'),
        ('x: "a#b"\n', 'x: "a#c"\n'),
        ("x: 'a # b'\n", "x: 'a # c'\n"),
        ('x: ["#1"]  # note\n', 'x: ["#2"]  # note\n'),
        ('x: 95\n', 'x: 90\n'),
        ('a:\n  b: 1\n', 'a:\n  b: 2\n'),
    ],
)
def test_a_difference_is_drift(upstream: str, vendored: str, tmp_path: Path) -> None:
    """A changed value fails wherever it stands."""
    assert drift(tmp_path, upstream, vendored) == 1


@pytest.mark.parametrize(
    ('upstream', 'vendored'),
    [
        ('# pack\nx: 95  # PY-TEST-002\n', '# copy\n\nx: 95\n'),
        ("why: it's fine # one\n", "why: it's fine # two\n"),
        ('deny:\n  # a note\n  - MIT # why\n', 'deny:\n  - MIT\n'),
    ],
)
def test_comments_and_blank_lines_are_not_drift(
    upstream: str, vendored: str, tmp_path: Path
) -> None:
    """A copy can carry its own comments."""
    assert drift(tmp_path, upstream, vendored) == 0
