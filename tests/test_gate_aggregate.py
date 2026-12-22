"""``scripts/gate-aggregate.sh`` counts only a skipped step as no finding (CI-035).

A cancelled step did not finish, so its check never ran. PDO-AGGCANCEL-001.
"""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'gate-aggregate.sh'


def _run(*pairs: str, advisory: str = 'false') -> subprocess.CompletedProcess[str]:
    """Run the aggregator with the given name=outcome pairs."""
    env = {**os.environ, 'ADVISORY': advisory}
    return subprocess.run(
        ['bash', str(SCRIPT), *pairs], capture_output=True, text=True, env=env, check=False
    )


def test_success_and_skipped_pass() -> None:
    """A skipped step is not a finding."""
    result = _run('ruff=success', 'mypy=skipped')
    assert result.returncode == 0
    assert 'All collected gates passed.' in result.stdout


def test_cancelled_step_fails() -> None:
    """A cancelled step is a finding and fails the job."""
    result = _run('ruff=success', 'mypy=cancelled')
    assert result.returncode == 1
    assert 'mypy(cancelled)' in result.stdout


def test_cancelled_step_is_reported_when_advisory() -> None:
    """Advisory mode reports the cancelled step and does not fail."""
    result = _run('mypy=cancelled', advisory='true')
    assert result.returncode == 0
    assert 'mypy(cancelled)' in result.stdout


def test_failure_fails() -> None:
    """A failed step fails the job."""
    assert _run('bandit=failure').returncode == 1
