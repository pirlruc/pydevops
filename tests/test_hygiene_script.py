"""ci_run_quality.sh writes the vulture and deptry reports the gate reads (PY-QUAL-003)."""

import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'ci_run_quality.sh'

VULTURE_STUB = """#!/bin/sh
printf '%s\\n' "$@" > "$APP_DIR/vulture-args"
echo "pkg/mod.py:3: unused function 'old' (60% confidence)"
exit 3
"""
DEPTRY_STUB = """#!/bin/sh
while [ $# -gt 0 ]; do
  if [ "$1" = "--json-output" ]; then echo '[]' > "$2"; fi
  shift
done
"""


def _stub(bindir: Path, name: str, body: str) -> None:
    path = bindir / name
    path.write_text(body, encoding='utf-8')
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _run(tmp_path: Path, gate: str) -> Path:
    app = tmp_path / 'app'
    app.mkdir()
    bindir = tmp_path / 'bin'
    bindir.mkdir()
    _stub(bindir, 'vulture', VULTURE_STUB)
    _stub(bindir, 'deptry', DEPTRY_STUB)
    out = app / 'out'
    env = {k: v for k, v in os.environ.items() if k != 'VULTURE_DEPTRY_GATE'}
    env.update(
        {
            'PATH': f'{bindir}:/usr/bin:/bin',
            'APP_DIR': str(app),
            'QUALITY_OUTPUT_DIR': str(out),
            'STRICTNESS_LEVEL': 'Low',
            'QUALITY_PHASES': 'security',
            'VULTURE_DEPTRY_GATE': gate,
            'GENERATED_PATHS': 'gen/api',
        }
    )
    result = subprocess.run(
        ['/bin/bash', str(SCRIPT)], check=False, capture_output=True, text=True, env=env, cwd=app
    )
    assert result.returncode == 0, result.stderr
    return out


def test_gate_on_writes_both_reports(tmp_path: Path) -> None:
    """vulture runs with the generated paths excluded and keeps its exit code."""
    out = _run(tmp_path, 'true')
    assert (out / 'deptry.json').read_text(encoding='utf-8').strip() == '[]'
    assert (out / 'vulture.exit').read_text(encoding='utf-8').strip() == '3'
    assert "unused function 'old'" in (out / 'vulture.txt').read_text(encoding='utf-8')
    args = (tmp_path / 'app' / 'vulture-args').read_text(encoding='utf-8').splitlines()
    assert args[args.index('--exclude') + 1].endswith(',gen/api')


def test_gate_off_skips_vulture(tmp_path: Path) -> None:
    """Without the input vulture does not run; deptry still reports."""
    out = _run(tmp_path, 'false')
    assert not (out / 'vulture.txt').exists()
    assert (out / 'deptry.json').exists()


PYTEST_STUB = """#!/bin/sh
printf '%s\\n' "$@" > "$APP_DIR/pytest-args"
"""
PYTHON_STUB = """#!/bin/sh
printf '%s\\n' "$@" > "$APP_DIR/python-args"
echo "error: stub"
exit 1
"""


def test_hypothesis_profile_checked_and_passed_to_pytest(tmp_path: Path) -> None:
    """The profile goes to pytest, and the check result is written for the gate."""
    app = tmp_path / 'app'
    (app / 'tests').mkdir(parents=True)
    bindir = tmp_path / 'bin'
    bindir.mkdir()
    _stub(bindir, 'pytest', PYTEST_STUB)
    # The check runs with the Python next to pytest, as in the caller venv.
    _stub(bindir, 'python', PYTHON_STUB)
    out = app / 'out'
    env = dict(os.environ)
    env.update(
        {
            'PATH': f'{bindir}:/usr/bin:/bin',
            'APP_DIR': str(app),
            'QUALITY_OUTPUT_DIR': str(out),
            'STRICTNESS_LEVEL': 'Low',
            'QUALITY_PHASES': 'test',
            'HYPOTHESIS_PROFILE': 'ci',
        }
    )
    result = subprocess.run(
        ['/bin/bash', str(SCRIPT)], check=False, capture_output=True, text=True, env=env, cwd=app
    )
    assert result.returncode == 0, result.stderr
    assert (
        '--hypothesis-profile=ci' in (app / 'pytest-args').read_text(encoding='utf-8').splitlines()
    )
    checked = (app / 'python-args').read_text(encoding='utf-8').splitlines()
    assert checked[0].endswith('/hypothesis_profile_check.py')
    assert checked[1:] == ['ci', 'tests']
    assert (out / 'hypothesis_profile.txt').read_text(encoding='utf-8') == 'error: stub\n'
