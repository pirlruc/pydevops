"""The security phase audits the consumer lock, not the tool environment."""

import os
import stat
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ci_run_quality.sh"


def _stub(directory: Path, name: str, body: str) -> None:
    path = directory / name
    path.write_text(body, encoding="utf-8")
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def _run(app: Path, bindir: Path) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PATH"] = f"{bindir}:/usr/bin:/bin"
    env["APP_DIR"] = str(app)
    env["QUALITY_PHASES"] = "security"
    env["QUALITY_OUTPUT_DIR"] = str(app / "out")
    env["STRICTNESS_LEVEL"] = "Low"
    return subprocess.run(
        ["/bin/bash", str(SCRIPT)],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def test_uv_lock_is_exported_and_audited(tmp_path: Path) -> None:
    """A uv.lock selects export plus a hashed requirements audit."""
    app = tmp_path / "app"
    app.mkdir()
    (app / "uv.lock").write_text("version = 1\n", encoding="utf-8")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    _stub(
        bindir,
        "uv",
        "#!/bin/sh\nprintf '%s\\n' \"$*\" > \"$APP_DIR/uv.args\"\nprintf 'pkg==1 --hash=sha256:aa\\n'\n",
    )
    _stub(
        bindir,
        "pip-audit",
        "#!/bin/sh\nprintf '%s\\n' \"$*\" > \"$APP_DIR/audit.args\"\n"
        "out=''\nprev=''\nfor arg in \"$@\"; do\n"
        "  if [ \"$prev\" = --output ]; then out=$arg; fi\n"
        "  prev=$arg\ndone\nprintf '{}\\n' > \"$out\"\n",
    )
    result = _run(app, bindir)
    assert result.returncode == 0, result.stderr
    assert (app / "uv.args").read_text(encoding="utf-8").strip() == (
        "export --frozen --format requirements-txt --no-emit-project"
    )
    audited = (app / "audit.args").read_text(encoding="utf-8")
    assert "--disable-pip" in audited
    assert "--require-hashes" in audited
    assert "-r" in audited
    assert "audit-requirements.txt" in audited


def test_requirements_file_is_audited_directly(tmp_path: Path) -> None:
    """requirements.txt is passed to pip-audit when no lock exists."""
    app = tmp_path / "app"
    app.mkdir()
    (app / "requirements.txt").write_text("pkg==1\n", encoding="utf-8")
    bindir = tmp_path / "bin"
    bindir.mkdir()
    _stub(
        bindir,
        "uv",
        "#!/bin/sh\nprintf '%s\\n' called > \"$APP_DIR/uv.args\"\nexit 1\n",
    )
    _stub(
        bindir,
        "pip-audit",
        "#!/bin/sh\nprintf '%s\\n' \"$*\" > \"$APP_DIR/audit.args\"\n"
        "out=''\nprev=''\nfor arg in \"$@\"; do\n"
        "  if [ \"$prev\" = --output ]; then out=$arg; fi\n"
        "  prev=$arg\ndone\nprintf '{}\\n' > \"$out\"\n",
    )
    result = _run(app, bindir)
    assert result.returncode == 0, result.stderr
    assert not (app / "uv.args").exists()
    audited = (app / "audit.args").read_text(encoding="utf-8")
    assert audited.startswith("-r requirements.txt ")
    assert "--disable-pip" not in audited


def test_missing_lock_audits_the_environment(tmp_path: Path) -> None:
    """No lock and no requirements file keeps the environment audit."""
    app = tmp_path / "app"
    app.mkdir()
    bindir = tmp_path / "bin"
    bindir.mkdir()
    _stub(
        bindir,
        "pip-audit",
        "#!/bin/sh\nprintf '%s\\n' \"$*\" > \"$APP_DIR/audit.args\"\n"
        "out=''\nprev=''\nfor arg in \"$@\"; do\n"
        "  if [ \"$prev\" = --output ]; then out=$arg; fi\n"
        "  prev=$arg\ndone\nprintf '{}\\n' > \"$out\"\n",
    )
    result = _run(app, bindir)
    assert result.returncode == 0, result.stderr
    assert (app / "audit.args").read_text(encoding="utf-8").strip() == (
        "--format json --output " + str(app / "out" / "pip_audit.json")
    )
