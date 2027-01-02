"""The license gate as python-quality.yml runs it, and its SPDX matching (PDO-AUDIT22-001-T1)."""

from __future__ import annotations

import json
import os
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import license_gate

pytestmark = pytest.mark.usefixtures('no_org_deny_list')

ROOT = Path(__file__).resolve().parent.parent
DENY = '["AGPL-3.0", "GPL-2.0-only"]'


def run_as_workflow(sbom: Path, deny: str = DENY) -> subprocess.CompletedProcess[str]:
    """Run the command of the ``license`` step of python-quality.yml."""
    workflow = (ROOT / '.github' / 'workflows' / 'python-quality.yml').read_text(encoding='utf-8')
    assert 'python -m scripts.license_gate\n' in workflow
    env = {**os.environ, 'SPDX_SBOM_PATH': str(sbom), 'LICENSE_DENY_LIST': deny}
    env['LICENSE_ALLOW_LIST'] = '[]'
    return subprocess.run(
        [sys.executable, '-m', 'scripts.license_gate'],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )


def write_sbom(folder: Path, *packages: dict[str, str]) -> Path:
    """Write an SPDX SBOM with the given packages."""
    sbom = folder / 'sbom-spdx.json'
    sbom.write_text(json.dumps({'packages': list(packages)}), encoding='utf-8')
    return sbom


def gate(folder: Path, monkeypatch: pytest.MonkeyPatch, allow: str, **licenses: str) -> int:
    """Run ``main`` on one package with the deny list and an allow list."""
    sbom = write_sbom(folder, {'name': 'p', **licenses})
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_DENY_LIST', DENY)
    monkeypatch.setenv('LICENSE_ALLOW_LIST', allow)
    return license_gate.main()


def test_the_command_fails_on_a_missing_sbom(tmp_path: Path) -> None:
    """A step that never calls main() passes everything."""
    result = run_as_workflow(tmp_path / 'absent.json')
    assert result.returncode == 1
    assert 'fails closed' in result.stderr


def test_the_command_fails_on_a_denied_license(tmp_path: Path) -> None:
    """The exit code of main() reaches the step."""
    sbom = write_sbom(tmp_path, {'name': 'a', 'licenseConcluded': 'AGPL-3.0-only'})
    assert run_as_workflow(sbom).returncode == 1


@pytest.mark.parametrize(
    'licenses',
    [
        {'licenseConcluded': 'NOASSERTION', 'licenseDeclared': 'AGPL-3.0-only'},
        {'licenseConcluded': 'NONE', 'licenseDeclared': 'AGPL-3.0-or-later'},
        {'licenseConcluded': 'MIT', 'licenseDeclared': 'AGPL-3.0-only'},
        {'licenseDeclared': 'MIT AND AGPL-3.0-only'},
        {'licenseDeclared': '(AGPL-3.0-only OR GPL-2.0-only) AND MIT'},
        {'licenseDeclared': 'LicenseRef-Foo-AGPL-3.0'},
        {'licenseDeclared': 'AGPL-3.0 with no operator'},
        {'licenseDeclared': '(AGPL-3.0-only'},
        {'licenseDeclared': '(MIT MIT) AGPL-3.0-only'},
        {'licenseDeclared': 'AND AGPL-3.0-only'},
        {'licenseDeclared': 'GPL-2.0-only WITH Classpath-exception-2.0'},
    ],
)
def test_a_denied_license_is_found(
    licenses: dict[str, str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """NOASSERTION in one field does not hide the other; expressions are read."""
    assert gate(tmp_path, monkeypatch, '[]', **licenses) == 1


@pytest.mark.parametrize(
    'expression',
    ['LGPL-2.0-only', 'LGPL-2.1-or-later', 'MIT OR AGPL-3.0-only', 'NOASSERTION', 'NONE'],
)
def test_a_license_that_is_not_denied_passes(
    expression: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A deny entry matches whole ids, and one side of an OR can be chosen."""
    assert gate(tmp_path, monkeypatch, '[]', licenseDeclared=expression) == 0


@pytest.mark.parametrize(
    ('expression', 'code'),
    [
        ('MIT', 0),
        ('Apache-2.0', 0),
        ('MIT OR LGPL-2.1-only', 0),
        ('MIT AND Apache-2.0', 0),
        ('MIT AND LGPL-2.1-only', 1),
        ('LicenseRef-Proprietary-MIT', 1),
        ('SMIT', 1),
        ('see the MIT text', 1),
        ('see the licence text', 1),
    ],
)
def test_every_part_of_an_expression_is_on_the_allow_list(
    expression: str, code: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An allowed id does not carry the rest of an AND, or a longer name."""
    allow = '["MIT", "Apache-2.0"]'
    assert gate(tmp_path, monkeypatch, allow, licenseDeclared=expression) == code


@pytest.mark.parametrize('text', ['{}', '[]', '{"packages": {}}', '{"packages": null}'])
def test_an_sbom_without_a_package_list_fails(
    text: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing was checked, so the gate does not pass (CI-035)."""
    sbom = tmp_path / 's.json'
    sbom.write_text(text, encoding='utf-8')
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_DENY_LIST', DENY)
    assert license_gate.main() == 3


def test_blank_entries_are_not_patterns() -> None:
    """A blank string would match every license."""
    assert license_gate._parse_deny_list('["", "  ", "MIT"]') == ['mit']


def test_the_allow_list_file_can_be_named(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """LICENSE_THRESHOLDS_PATH names the file; an unreadable list allows nothing extra."""
    profile = tmp_path / 'p.yml'
    profile.write_text('license_allow_list: [MIT]\n', encoding='utf-8')
    monkeypatch.setenv('LICENSE_THRESHOLDS_PATH', str(profile))
    assert license_gate._thresholds_path() == profile
    assert license_gate.load_allow_list_from_thresholds(profile) == []


def test_the_module_entry_point_exits_with_the_result_of_main(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """``python -m scripts.license_gate`` returns what ``main`` returns."""
    monkeypatch.setenv('SPDX_SBOM_PATH', str(tmp_path / 'absent.json'))
    monkeypatch.setenv('LICENSE_DENY_LIST', DENY)
    monkeypatch.delitem(sys.modules, 'scripts.license_gate')
    with pytest.raises(SystemExit) as raised:
        runpy.run_module('scripts.license_gate', run_name='__main__')
    assert raised.value.code == 1
