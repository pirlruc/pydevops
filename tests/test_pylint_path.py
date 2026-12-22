"""Pylint resolves test helpers such as conftest (PDO-LINT-001)."""

import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ci_run_quality.sh"

# Records PYTHONPATH, then prints a score line like pylint does.
PYLINT_STUB = """#!/bin/sh
printf '%s\\n' "${PYTHONPATH:-}" > "$APP_DIR/pylint-pythonpath"
echo 'Your code has been rated at 10.00/10'
"""


def _pythonpath_seen(app: Path, bindir: Path, inherited: str = "") -> list[str]:
    stub = bindir / "pylint"
    stub.write_text(PYLINT_STUB, encoding="utf-8")
    stub.chmod(stub.stat().st_mode | stat.S_IXUSR)
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH"}
    env.update(
        {
            "PATH": f"{bindir}:/usr/bin:/bin",
            "APP_DIR": str(app),
            "QUALITY_OUTPUT_DIR": str(app / "out"),
            "STRICTNESS_LEVEL": "Low",
            "QUALITY_PHASES": "static",
        }
    )
    if inherited:
        env["PYTHONPATH"] = inherited
    result = subprocess.run(
        ["/bin/bash", str(SCRIPT)],
        check=False,
        capture_output=True,
        text=True,
        env=env,
        cwd=app,
    )
    assert result.returncode == 0, result.stderr
    raw = (app / "pylint-pythonpath").read_text(encoding="utf-8").strip()
    return [p for p in raw.split(":") if p]


def _dirs(tmp_path: Path) -> tuple[Path, Path]:
    app = tmp_path / "app"
    app.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    return app, bindir


def test_tests_dir_on_pythonpath(tmp_path: Path) -> None:
    """A tests/ directory is importable, so `import conftest` is no import-error."""
    app, bindir = _dirs(tmp_path)
    (app / "tests").mkdir()
    assert "tests" in _pythonpath_seen(app, bindir)


def test_src_and_tests_on_pythonpath_keep_inherited(tmp_path: Path) -> None:
    """src/ and tests/ come first, and an inherited PYTHONPATH is kept."""
    app, bindir = _dirs(tmp_path)
    (app / "src").mkdir()
    (app / "tests").mkdir()
    seen = _pythonpath_seen(app, bindir, inherited="/opt/extra")
    assert seen[:2] == ["src", "tests"]
    assert seen[-1] == "/opt/extra"


def test_no_test_dir_leaves_pythonpath(tmp_path: Path) -> None:
    """Without src/ or tests/, nothing is added."""
    app, bindir = _dirs(tmp_path)
    assert _pythonpath_seen(app, bindir) == []
