"""The gzip stand-in lets tar unpack uv in a non-root image without gzip (PDO-SEC-01)."""

import gzip
import io
import runpy
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

from scripts import gzip_decompress

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'gzip_decompress.py'
ACTION = ROOT / '.github' / 'actions' / 'setup-uv-python' / 'action.yml'


def _main(
    args: list[str],
    data: bytes,
    monkeypatch: pytest.MonkeyPatch,
    capsysbinary: pytest.CaptureFixture[bytes],
) -> tuple[int, bytes, bytes]:
    monkeypatch.setattr(sys, 'stdin', io.TextIOWrapper(io.BytesIO(data)))
    code = gzip_decompress.main(args)
    out, err = capsysbinary.readouterr()
    return code, out, err


@pytest.mark.parametrize('flag', ['-d', '-dc', '-cd', '--decompress', '--uncompress'])
def test_decompresses_stdin_to_stdout(
    flag: str, monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """Each form of the flag tar may pass decompresses stdin."""
    code, out, _ = _main([flag], gzip.compress(b'uv archive bytes'), monkeypatch, capsysbinary)
    assert code == 0
    assert out == b'uv archive bytes'


@pytest.mark.parametrize('args', [[], ['-c'], ['-d', 'file.gz'], ['-9'], ['--fast']])
def test_refuses_anything_but_decompressing_stdin(
    args: list[str], monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """Compression and file arguments are refused, not guessed."""
    code, out, err = _main(args, gzip.compress(b'x'), monkeypatch, capsysbinary)
    assert code == 2
    assert out == b''
    assert b'only decompresses stdin' in err


def test_bad_input_fails(
    monkeypatch: pytest.MonkeyPatch, capsysbinary: pytest.CaptureFixture[bytes]
) -> None:
    """Data that is not gzip fails, so tar reports a broken archive."""
    code, _, err = _main(['-d'], b'not gzip', monkeypatch, capsysbinary)
    assert code == 1
    assert b'gzip stand-in' in err


def test_runs_as_a_script(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run as a script, it exits with the code of main()."""
    monkeypatch.setattr(sys, 'argv', ['gzip', '-9'])
    monkeypatch.delitem(sys.modules, 'scripts.gzip_decompress')
    with pytest.raises(SystemExit) as raised:
        runpy.run_module('scripts.gzip_decompress', run_name='__main__')
    assert raised.value.code == 2


def test_tar_unpacks_through_the_stand_in(tmp_path: Path) -> None:
    """GNU tar -z runs 'gzip -d'; with the stand-in first on PATH it unpacks."""
    payload = tmp_path / 'uv'
    payload.write_bytes(b'#!/bin/sh\n')
    archive = tmp_path / 'uv.tar.gz'
    with tarfile.open(archive, 'w:gz') as tar:
        tar.add(payload, arcname='uv-x86_64/uv')
    shim = tmp_path / 'bin'
    shim.mkdir()
    (shim / 'gzip').write_text(
        f'#!/bin/sh\nexec "{sys.executable}" "{SCRIPT}" "$@"\n', encoding='utf-8'
    )
    (shim / 'gzip').chmod(0o755)
    out = tmp_path / 'out'
    out.mkdir()
    env = {'PATH': f'{shim}:/usr/bin:/bin'}
    subprocess.run(['tar', 'xzf', str(archive), '-C', str(out)], env=env, check=True)
    assert (out / 'uv-x86_64' / 'uv').read_bytes() == b'#!/bin/sh\n'


def test_action_uses_apt_only_as_root() -> None:
    """The action runs apt-get only as root and otherwise puts the stand-in on PATH."""
    text = ACTION.read_text(encoding='utf-8')
    assert 'if [ "$(id -u)" -eq 0 ]; then' in text
    assert 'scripts/gzip_decompress.py' in text
    assert '>>"${GITHUB_PATH}"' in text
