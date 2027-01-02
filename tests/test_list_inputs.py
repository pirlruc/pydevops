"""List inputs split on commas and line breaks alike (PDO-LISTALL-001, CI-035)."""

import os
import stat
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'ci_run_quality.sh'
RUFF_ACTION = ROOT / '.github' / 'actions' / 'qa-app-install-and-ruff' / 'action.yml'


def _stub(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text(body, encoding='utf-8')
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _security_stubs(app: Path, bindir: Path) -> None:
    (app / 'uv.lock').write_text('version = 1\n', encoding='utf-8')
    _stub(bindir, 'uv', "#!/bin/sh\nprintf 'pkg==1 --hash=sha256:aa\\n'\n")
    _stub(
        bindir,
        'pip-audit',
        '#!/bin/sh\ntouch "$APP_DIR/audited"\n'
        "out=''\nprev=''\nfor arg in \"$@\"; do\n"
        '  if [ "$prev" = --output ]; then out=$arg; fi\n'
        '  prev=$arg\ndone\nprintf \'{}\\n\' > "$out"\n',
    )


def _run_quality(app: Path, bindir: Path, **extra: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env['PATH'] = f'{bindir}:/usr/bin:/bin'
    env['APP_DIR'] = str(app)
    env['QUALITY_OUTPUT_DIR'] = str(app / 'out')
    env['STRICTNESS_LEVEL'] = 'Low'
    env.update(extra)
    return subprocess.run(
        ['/bin/bash', str(SCRIPT)],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def _dirs(tmp_path: Path) -> tuple[Path, Path]:
    app = tmp_path / 'app'
    app.mkdir()
    bindir = tmp_path / 'bin'
    bindir.mkdir()
    return app, bindir


def test_phase_on_a_later_line_runs(tmp_path: Path) -> None:
    """A phase after a line break is selected, not dropped."""
    app, bindir = _dirs(tmp_path)
    _security_stubs(app, bindir)
    result = _run_quality(app, bindir, QUALITY_PHASES='\nsecurity\n')
    assert result.returncode == 0, result.stderr
    assert (app / 'audited').exists()


def test_phases_separated_by_spaces_run(tmp_path: Path) -> None:
    """A space separates phases like a comma does."""
    app, bindir = _dirs(tmp_path)
    _security_stubs(app, bindir)
    result = _run_quality(app, bindir, QUALITY_PHASES=' Security ')
    assert result.returncode == 0, result.stderr
    assert (app / 'audited').exists()


def test_unknown_phase_fails(tmp_path: Path) -> None:
    """A misspelled phase fails instead of running nothing."""
    app, bindir = _dirs(tmp_path)
    result = _run_quality(app, bindir, QUALITY_PHASES='securty')
    assert result.returncode != 0
    assert 'unknown quality phase: securty' in result.stderr


def test_generated_path_on_a_later_line_is_checked(tmp_path: Path) -> None:
    """An absolute generated path on the second line is rejected."""
    app, bindir = _dirs(tmp_path)
    result = _run_quality(app, bindir, QUALITY_PHASES='security', GENERATED_PATHS='gen\n/abs')
    assert result.returncode == 1
    assert 'generated path must be a relative path: /abs' in result.stderr


def _ruff_step_script() -> str:
    action = yaml.safe_load(RUFF_ACTION.read_text(encoding='utf-8'))
    for step in action['runs']['steps']:
        if 'GENERATED' in step.get('env', {}):
            return str(step['run'])
    raise AssertionError('no step reads GENERATED')


def test_ruff_action_checks_every_generated_line(tmp_path: Path) -> None:
    """The Ruff action rejects a bad generated path on a later line."""
    app, bindir = _dirs(tmp_path)
    _stub(bindir, 'ruff', '#!/bin/sh\nexit 0\n')
    env = os.environ.copy()
    env.update(
        {
            'PATH': f'{bindir}:/usr/bin:/bin',
            'HOME': str(tmp_path),
            'WS': str(tmp_path),
            'WD': 'app',
            'OUT': str(app / 'out'),
            'TMP': str(tmp_path),
            'GENERATED': 'gen\n../escape',
            'GITHUB_ACTION_PATH': str(RUFF_ACTION.parent),
        }
    )
    result = subprocess.run(
        ['/bin/bash', '-c', _ruff_step_script()],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 1
    assert 'generated path must be a relative path: ../escape' in result.stderr
