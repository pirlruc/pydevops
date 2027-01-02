"""A warning does not hide the Hypothesis profile result (PDO-PROFILEOUT-001-T1)."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from scripts.quality_gates.gates_hygiene import gate_hypothesis_profile
from tests.test_hypothesis_profile_check import FAKE_INIT

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'ci_run_quality.sh'
# The dependency warns on standard error and prints on standard output.
NOISY = """import warnings

warnings.warn('a dependency is deprecated')
print('DeprecationWarning: printed on stdout')
"""


def write(folder: Path, name: str, text: str) -> None:
    """Write one file and its folders."""
    (folder / name).parent.mkdir(parents=True, exist_ok=True)
    (folder / name).write_text(text, encoding='utf-8')


def run_phase(folder: Path, conftest: str) -> Path:
    """Run the test phase of a project whose conftest is ``conftest``; return the output folder."""
    write(folder, 'site/hypothesis/__init__.py', FAKE_INIT)
    write(folder, 'site/hypothesis/errors.py', 'class InvalidArgument(Exception):\n    pass\n')
    write(folder, 'tests/conftest.py', conftest)
    write(folder, 'bin/pytest', '#!/bin/sh\n')
    (folder / 'bin' / 'pytest').chmod(0o755)
    (folder / 'bin' / 'python').symlink_to(sys.executable)
    env = {
        **os.environ,
        'PATH': f'{folder / "bin"}:/usr/bin:/bin',
        'PYTHONPATH': str(folder / 'site'),
        'APP_DIR': str(folder),
        'QUALITY_OUTPUT_DIR': str(folder / 'out'),
        'STRICTNESS_LEVEL': 'Low',
        'QUALITY_PHASES': 'test',
        'HYPOTHESIS_PROFILE': 'ci',
    }
    command = ['/bin/bash', str(SCRIPT)]
    subprocess.run(command, env=env, cwd=folder, check=True, capture_output=True, timeout=60)
    return folder / 'out'


def profile(derandomize: bool) -> str:
    """Return a noisy conftest that registers the ``ci`` profile."""
    register = f"hypothesis.settings.register_profile('ci', derandomize={derandomize})\n"
    return f'{NOISY}\nimport hypothesis\n\n{register}'


@pytest.mark.parametrize(('derandomize', 'ok'), [(True, True), (False, False)])
def test_the_gate_reads_the_result_and_nothing_else(
    derandomize: bool, ok: bool, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A correct profile passes with warnings, and a wrong one fails with its reason."""
    monkeypatch.setenv('HYPOTHESIS_PROFILE', 'ci')
    rows, _ = gate_hypothesis_profile(run_phase(tmp_path, profile(derandomize)))
    assert rows[0]['ok'] is ok
    assert 'derandomize' in str(rows[0]['actual'])


def test_a_crash_of_the_check_shows_its_last_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A conftest that raises leaves no result; the gate still names the reason."""
    monkeypatch.setenv('HYPOTHESIS_PROFILE', 'ci')
    rows, failures = gate_hypothesis_profile(run_phase(tmp_path, "raise RuntimeError('broken')\n"))
    assert failures == ['hypothesis profile']
    assert 'RuntimeError: broken' in str(rows[0]['actual'])
