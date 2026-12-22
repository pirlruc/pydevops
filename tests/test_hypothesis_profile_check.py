"""The Hypothesis CI profile check (PY-TEST-004)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from scripts import hypothesis_profile_check as hpc

FAKE_INIT = """
from hypothesis.errors import InvalidArgument


class _Settings:
    def __init__(self, derandomize):
        self.derandomize = derandomize


class settings:
    _profiles = {}

    @classmethod
    def register_profile(cls, name, derandomize=False):
        cls._profiles[name] = _Settings(derandomize)

    @classmethod
    def get_profile(cls, name):
        if name not in cls._profiles:
            raise InvalidArgument(name)
        return cls._profiles[name]
"""


@pytest.fixture
def isolated(monkeypatch: pytest.MonkeyPatch) -> None:
    """Restore sys.path and drop cached fake modules around each test."""
    monkeypatch.setattr(sys, 'path', list(sys.path))
    for name in ('hypothesis', 'hypothesis.errors', 'conftest'):
        monkeypatch.delitem(sys.modules, name, raising=False)


@pytest.fixture
def fake_hypothesis(tmp_path: Path, isolated: None, monkeypatch: pytest.MonkeyPatch) -> None:
    pkg = tmp_path / 'site' / 'hypothesis'
    pkg.mkdir(parents=True)
    (pkg / '__init__.py').write_text(FAKE_INIT, encoding='utf-8')
    (pkg / 'errors.py').write_text(
        'class InvalidArgument(Exception):\n    pass\n', encoding='utf-8'
    )
    monkeypatch.syspath_prepend(str(tmp_path / 'site'))


def _tests(tmp_path: Path, conftest: str | None) -> Path:
    tests = tmp_path / 'tests'
    tests.mkdir()
    if conftest is not None:
        (tests / 'conftest.py').write_text(conftest, encoding='utf-8')
    return tests


@pytest.mark.usefixtures('fake_hypothesis')
def test_derandomized_profile_passes(tmp_path: Path) -> None:
    tests = _tests(
        tmp_path,
        'from hypothesis import settings\nsettings.register_profile("ci", derandomize=True)\n',
    )
    assert hpc.check('ci', tests) == "ok: profile 'ci' is derandomized"


@pytest.mark.usefixtures('fake_hypothesis')
def test_random_profile_fails(tmp_path: Path) -> None:
    tests = _tests(tmp_path, 'from hypothesis import settings\nsettings.register_profile("ci")\n')
    assert hpc.check('ci', tests) == "error: profile 'ci' does not set derandomize=True"


@pytest.mark.usefixtures('fake_hypothesis')
def test_unknown_profile_fails(tmp_path: Path) -> None:
    tests = _tests(
        tmp_path,
        'from hypothesis import settings\nsettings.register_profile("dev", derandomize=True)\n',
    )
    assert hpc.check('ci', tests).startswith("error: profile 'ci' is not registered")


@pytest.mark.usefixtures('fake_hypothesis')
def test_missing_conftest_fails(tmp_path: Path) -> None:
    tests = _tests(tmp_path, None)
    assert 'conftest.py registers the profile' in hpc.check('ci', tests)


@pytest.mark.usefixtures('fake_hypothesis')
def test_broken_conftest_fails(tmp_path: Path) -> None:
    tests = _tests(tmp_path, 'def broken(:\n')
    assert hpc.check('ci', tests).startswith('error: importing')


@pytest.mark.usefixtures('isolated')
def test_hypothesis_not_installed_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, 'hypothesis', None)
    assert (
        hpc.check('ci', _tests(tmp_path, ''))
        == 'error: hypothesis is not installed in the test environment'
    )


@pytest.mark.usefixtures('fake_hypothesis')
def test_main_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tests = _tests(
        tmp_path,
        'from hypothesis import settings\nsettings.register_profile("ci", derandomize=True)\n',
    )
    assert hpc.main(['prog', 'ci', str(tests)]) == 0
    assert capsys.readouterr().out.startswith('ok:')
    assert hpc.main(['prog', 'other', str(tests)]) == 1
    assert hpc.main(['prog']) == 2
