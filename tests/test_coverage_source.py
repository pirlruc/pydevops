"""Coverage counts the modules no test imports (PDO-COVSRC-001, CI-035)."""

import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'ci_run_quality.sh'

# Writes its arguments one per line, then a passing coverage report.
PYTEST_STUB = """#!/bin/sh
printf '%s\\n' "$@" > "$APP_DIR/pytest-args"
for arg in "$@"; do
  case "$arg" in
    --cov-report=json:*) printf '{"totals":{"percent_covered":100}}\\n' > "${arg#--cov-report=json:}" ;;
  esac
done
"""


def _run_test_phase(app: Path, bindir: Path) -> list[str]:
    stub = bindir / 'pytest'
    stub.write_text(PYTEST_STUB, encoding='utf-8')
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{bindir}:/usr/bin:/bin',
            'APP_DIR': str(app),
            'QUALITY_OUTPUT_DIR': str(app / 'out'),
            'STRICTNESS_LEVEL': 'Low',
            'QUALITY_PHASES': 'test',
        }
    )
    result = subprocess.run(
        ['/bin/bash', str(SCRIPT)],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    return (app / 'pytest-args').read_text(encoding='utf-8').splitlines()


def _dirs(tmp_path: Path) -> tuple[Path, Path]:
    app = tmp_path / 'app'
    app.mkdir()
    bindir = tmp_path / 'bin'
    bindir.mkdir()
    return app, bindir


def test_src_layout_measures_src(tmp_path: Path) -> None:
    """A src layout measures src, so a module no test imports counts as missed.

    With --cov=. coverage.py does not descend into src/, which has no
    __init__.py, and an untested module never reaches the report.
    """
    app, bindir = _dirs(tmp_path)
    (app / 'src' / 'pkg').mkdir(parents=True)
    args = _run_test_phase(app, bindir)
    assert '--cov=src' in args
    assert '--cov=.' not in args


def test_flat_layout_measures_the_directory(tmp_path: Path) -> None:
    """Without src/, the working directory is measured as before."""
    app, bindir = _dirs(tmp_path)
    args = _run_test_phase(app, bindir)
    assert '--cov=.' in args
