"""Booleans in the mutmut stats, and the radon_metrics import (PDO-AUDIT22-001-T6)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from scripts import mutmut_score_gate


@pytest.mark.parametrize(('killed', 'survived'), [(True, 0), (1, False)])
def test_a_boolean_is_not_a_mutant_count(killed: object, survived: object) -> None:
    """``True`` is an int in Python and no count in a report."""
    assert mutmut_score_gate._score_from_stats({'killed': killed, 'survived': survived}) is None


def test_radon_metrics_imports_first() -> None:
    """The module does not need quality_gates to be imported before it."""
    root = Path(__file__).resolve().parent.parent
    command = [sys.executable, '-c', 'import scripts.radon_metrics']
    result = subprocess.run(command, cwd=root, capture_output=True, timeout=60, check=False)
    assert result.returncode == 0, result.stderr.decode()
