"""The secrets scan picks one Gitleaks settings file (PDO-SECRETS-001)."""

import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'gitleaks_config.sh'


def _pick(root: Path, workdir: str | None = None) -> tuple[int, str, str]:
    args = ['/bin/bash', str(SCRIPT), str(root)]
    if workdir is not None:
        args.append(workdir)
    result = subprocess.run(args, check=False, capture_output=True, text=True)
    return result.returncode, result.stdout.strip(), result.stderr


def _settings(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    toml = path / '.gitleaks.toml'
    toml.write_text('[extend]\nuseDefault = true\n', encoding='utf-8')
    return toml


def test_working_directory_settings_win(tmp_path: Path) -> None:
    """Settings in the working directory are used even when the root has some."""
    _settings(tmp_path)
    project = _settings(tmp_path / 'app')
    code, out, err = _pick(tmp_path, 'app')
    assert (code, out) == (0, str(project))
    assert str(project) in err


def test_root_settings_without_project_settings(tmp_path: Path) -> None:
    """Without settings in the working directory, the root file is used."""
    root_toml = _settings(tmp_path)
    (tmp_path / 'app').mkdir()
    code, out, err = _pick(tmp_path, 'app')
    assert (code, out) == (0, str(root_toml))
    assert str(root_toml) in err


def test_root_scan_uses_root_settings(tmp_path: Path) -> None:
    """A project at the root reads the root file."""
    _settings(tmp_path)
    code, out, _err = _pick(tmp_path)
    assert code == 0
    assert Path(out) == tmp_path / '.' / '.gitleaks.toml'


def test_no_settings_uses_built_in_rules(tmp_path: Path) -> None:
    """With neither file nothing is printed and the log says so."""
    (tmp_path / 'app').mkdir()
    code, out, err = _pick(tmp_path, 'app')
    assert (code, out) == (0, '')
    assert 'built-in rules' in err


@pytest.mark.parametrize('workdir', ['../other', 'app/../../x', '/etc'])
def test_working_directory_outside_fails(tmp_path: Path, workdir: str) -> None:
    """A working directory outside the repository is refused."""
    code, out, _err = _pick(tmp_path, workdir)
    assert (code, out) == (2, '')
