"""Tests for scripts.package_check using hand-built archives."""

from __future__ import annotations

import io
import runpy
import subprocess
import sys
import tarfile
import zipfile
from pathlib import Path

import pytest

from scripts import package_check as pc


def make_wheel(
    dist: Path,
    version: str = '1.0.0',
    files: tuple[str, ...] = ('pkg/__init__.py',),
    name: str = 'pkg',
) -> Path:
    """Write a minimal wheel and return its path."""
    path = dist / f'{name}-{version}-py3-none-any.whl'
    info = f'{name}-{version}.dist-info'
    record = ''.join(f'{f},,\n' for f in (*files, f'{info}/METADATA', f'{info}/RECORD'))
    with zipfile.ZipFile(path, 'w') as archive:
        for f in files:
            archive.writestr(f, '')
        archive.writestr(
            f'{info}/METADATA', f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n'
        )
        archive.writestr(f'{info}/RECORD', record)
    return path


def make_sdist(
    dist: Path, version: str = '1.0.0', name: str = 'pkg', pkg_info: bool = True
) -> Path:
    """Write a minimal sdist and return its path."""
    path = dist / f'{name}-{version}.tar.gz'
    body = f'Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n'.encode()
    with tarfile.open(path, 'w:gz') as archive:
        entries = [('PKG-INFO', body)] if pkg_info else []
        entries.append(('src/PKG-INFO', b'Version: 0\n'))
        for rel, data in entries:
            info = tarfile.TarInfo(f'{name}-{version}/{rel}')
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
        directory = tarfile.TarInfo(f'{name}-{version}/PKG-INFO.d')
        directory.type = tarfile.DIRTYPE
        archive.addfile(directory)
    return path


@pytest.fixture(autouse=True)
def fake_twine(monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    """Replace the twine subprocess with a recorder that succeeds."""
    calls: list[list[str]] = []

    def run(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, '', '')

    monkeypatch.setattr(subprocess, 'run', run)
    return calls


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    """A dist directory holding a consistent wheel and sdist."""
    make_wheel(tmp_path)
    make_sdist(tmp_path)
    return tmp_path


def test_success_writes_outputs(
    dist: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str], fake_twine: list[list[str]]
) -> None:
    """A good package passes and writes the four outputs."""
    out = tmp_path / 'gh.txt'
    argv = ['--dist', str(dist), '--expected', '1.0.0', '--github-output', str(out)]
    assert pc.main(argv) == 0
    assert out.read_text() == (
        'version=1.0.0\nwheel=pkg-1.0.0-py3-none-any.whl\nsdist=pkg-1.0.0.tar.gz\nimport_name=pkg\n'
    )
    assert 'package ok' in capsys.readouterr().out
    assert fake_twine[0][1:5] == ['-m', 'twine', 'check', '--strict']
    assert len(fake_twine[0]) == 7


def test_github_output_from_env(
    dist: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """GITHUB_OUTPUT is the default output file; no file means no write."""
    out = tmp_path / 'env.txt'
    monkeypatch.setenv('GITHUB_OUTPUT', str(out))
    assert pc.main(['--dist', str(dist)]) == 0
    assert 'version=1.0.0' in out.read_text()
    monkeypatch.delenv('GITHUB_OUTPUT')
    assert pc.main(['--dist', str(dist), '--expected', '']) == 0


def test_missing_wheel(dist: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A missing wheel fails and names what was found."""
    next(dist.glob('*.whl')).unlink()
    assert pc.main(['--dist', str(dist)]) == 1
    assert 'pkg-1.0.0.tar.gz' in capsys.readouterr().err


def test_empty_dist(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An empty directory reports nothing found."""
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert 'nothing' in capsys.readouterr().err


def test_two_wheels(dist: Path) -> None:
    """Two wheels fail closed."""
    make_wheel(dist, version='1.0.1')
    assert pc.main(['--dist', str(dist)]) == 1


def test_wheel_sdist_mismatch(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Different wheel and sdist versions fail."""
    make_wheel(tmp_path, '1.0.0')
    make_sdist(tmp_path, '1.0.1')
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert 'differs from sdist' in capsys.readouterr().err


def test_expected_mismatch(dist: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A version other than the expected one fails."""
    assert pc.main(['--dist', str(dist), '--expected', '9.9.9']) == 1
    assert 'differs from expected' in capsys.readouterr().err


def test_expected_equivalent_form(dist: Path) -> None:
    """Versions compare as versions, not strings."""
    assert pc.main(['--dist', str(dist), '--expected', '1.0']) == 0


@pytest.mark.parametrize('expected', ['v1.0.0', 'V1.0.0'])
def test_v_prefix_rejected(dist: Path, expected: str, capsys: pytest.CaptureFixture[str]) -> None:
    """A leading v is rejected with a clear message."""
    assert pc.main(['--dist', str(dist), '--expected', expected]) == 1
    assert 'leading v' in capsys.readouterr().err


def test_invalid_expected(dist: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An unparsable expected version fails."""
    assert pc.main(['--dist', str(dist), '--expected', 'banana']) == 1
    assert 'not a valid version' in capsys.readouterr().err


def test_invalid_package_version(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An unparsable package version fails."""
    make_wheel(tmp_path, 'bad.version')
    make_sdist(tmp_path, 'bad.version')
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert 'not a valid version' in capsys.readouterr().err


def test_ambiguous_import_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """Two top-level names fail unless one is chosen."""
    make_wheel(tmp_path, files=('a/__init__.py', 'b.py', 'a/deep/x.py', 'data.txt'))
    make_sdist(tmp_path)
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert "['a', 'b']" in capsys.readouterr().err
    assert pc.main(['--dist', str(tmp_path), '--import-name', 'a']) == 0


def test_no_import_name(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A wheel with no importable names fails."""
    make_wheel(tmp_path, files=('data.txt',))
    make_sdist(tmp_path)
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert 'none' in capsys.readouterr().err


def test_single_module_import_name(tmp_path: Path) -> None:
    """A single-file module is an import name."""
    make_wheel(tmp_path, files=('mod.py',))
    make_sdist(tmp_path)
    assert pc.check_package(tmp_path, '', '')['import_name'] == 'mod'


def test_wheel_without_record(tmp_path: Path) -> None:
    """A wheel without RECORD has no candidates."""
    path = tmp_path / 'pkg-1.0.0-py3-none-any.whl'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('pkg-1.0.0.dist-info/METADATA', 'Version: 1.0.0\n')
    assert pc.top_level_names(path) == []


def test_wheel_without_metadata(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A wheel without METADATA fails."""
    with zipfile.ZipFile(tmp_path / 'pkg-1.0.0-py3-none-any.whl', 'w') as archive:
        archive.writestr('pkg/__init__.py', '')
    make_sdist(tmp_path)
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert 'METADATA' in capsys.readouterr().err


def test_sdist_without_pkg_info(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """An sdist without a root PKG-INFO fails."""
    make_wheel(tmp_path)
    make_sdist(tmp_path, pkg_info=False)
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert 'no PKG-INFO' in capsys.readouterr().err


def test_corrupt_archive(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """A corrupt archive is a check failure, not a traceback."""
    (tmp_path / 'pkg-1.0.0-py3-none-any.whl').write_bytes(b'not a zip')
    make_sdist(tmp_path)
    assert pc.main(['--dist', str(tmp_path)]) == 1
    assert 'package check failed' in capsys.readouterr().err


def test_sdist_member_without_data(tmp_path: Path) -> None:
    """A PKG-INFO member that cannot be read is skipped."""
    path = tmp_path / 'pkg-1.0.0.tar.gz'
    with tarfile.open(path, 'w:gz') as archive:
        link = tarfile.TarInfo('pkg-1.0.0/PKG-INFO')
        link.type = tarfile.SYMTYPE
        link.linkname = 'elsewhere'
        archive.addfile(link)
    with pytest.raises(pc.PackageCheckError):
        pc.read_sdist_metadata(path)


def test_twine_failure(
    dist: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A non-zero twine exit fails the check."""

    def run(cmd: list[str], **_: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(cmd, 1, 'bad readme', '')

    monkeypatch.setattr(subprocess, 'run', run)
    assert pc.main(['--dist', str(dist)]) == 1
    assert 'bad readme' in capsys.readouterr().err


def test_dist_required() -> None:
    """A missing --dist is a usage error with exit 2."""
    with pytest.raises(SystemExit) as info:
        pc.main([])
    assert info.value.code == 2


def test_module_entry_point(dist: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Running the module as a script exits with the check status."""
    monkeypatch.setattr(sys, 'argv', ['package_check', '--dist', str(dist)])
    monkeypatch.delitem(sys.modules, 'scripts.package_check')
    with pytest.raises(SystemExit) as info:
        runpy.run_module('scripts.package_check', run_name='__main__')
    assert info.value.code == 0


def test_skip_import_name_accepts_two_packages(tmp_path: Path) -> None:
    """A release that imports nothing needs no single import name."""
    make_wheel(tmp_path, files=('a/__init__.py', 'b/__init__.py'))
    make_sdist(tmp_path)
    assert pc.main(['--dist', str(tmp_path), '--skip-import-name', '--expected', '1.0.0']) == 0
