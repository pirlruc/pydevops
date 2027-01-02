"""The project version and every example pin name the newest release (PDO-BUG-08, REL-VER-001)."""

import re
import tomllib
from pathlib import Path

import pytest

import devops_quality

ROOT = Path(__file__).resolve().parents[1]
PIN = re.compile(r'pydevops/\.github/(?:workflows|actions)/[\w./-]+@(\S+)|devops_ref: *(\S+)')
PLACEHOLDER = re.compile(r'^(<tag>|vX\.Y\.Z\S*)$')


def _release() -> str:
    text = (ROOT / 'CHANGELOG.md').read_text(encoding='utf-8')
    found = re.search(r'^## \[(\d+\.\d+\.\d+)\]', text, re.M)
    assert found, 'CHANGELOG.md names no release'
    return found.group(1)


def _documents() -> list[Path]:
    return [
        ROOT / 'README.md',
        ROOT / 'docs' / 'workflows.md',
        *sorted((ROOT / 'examples').glob('*')),
    ]


def test_project_version_is_the_release() -> None:
    """pyproject.toml and the package carry the version of the newest release."""
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text(encoding='utf-8'))['project']
    assert project['version'] == _release()
    assert devops_quality.__version__ == _release()


@pytest.mark.parametrize('path', _documents(), ids=lambda p: str(p.relative_to(ROOT)))
def test_examples_pin_the_release(path: Path) -> None:
    """Each concrete pin and devops_ref names the newest release; placeholders stay."""
    pins = {a or b for a, b in PIN.findall(path.read_text(encoding='utf-8'))}
    concrete = {pin for pin in pins if not PLACEHOLDER.match(pin)}
    assert concrete <= {_release()}, f'{path.name} pins {sorted(concrete)}'
