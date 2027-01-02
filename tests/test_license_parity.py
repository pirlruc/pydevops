"""One license matching rule with the commondevops gate (PDO-AUDIT22-001-T21).

``SHARED`` holds the verdicts that ``scripts/license_gate.py`` of commondevops
v6.36.1 returned for these SBOM fixtures. The two deliberate differences are the
reason this repository keeps its own gate: the shared one has no allow list and
no deviation record check.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts import license_gate

ORG = ['AGPL-3.0', 'SSPL-1.0', 'BUSL-1.1', 'Commons-Clause', 'CC-BY-NC']
GPL2 = [*ORG, 'GPL-2.0-only']
ROOT = Path(__file__).resolve().parent.parent
WORKFLOW = ROOT / '.github' / 'workflows' / 'python-quality.yml'


def pkg(name: str, declared: str, concluded: str = 'NOASSERTION') -> dict[str, str]:
    """Return one SPDX package as syft writes it."""
    return {'name': name, 'licenseConcluded': concluded, 'licenseDeclared': declared}


def gate(
    folder: Path,
    monkeypatch: pytest.MonkeyPatch,
    packages: list[Any] | None,
    deny: list[str] = ORG,
    own: str = '',
) -> int:
    """Run ``main``; ``packages`` None writes no SBOM."""
    sbom = folder / 'sbom.json'
    if packages is not None:
        sbom.write_text(json.dumps({'packages': packages}), encoding='utf-8')
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_DENY_LIST', json.dumps(deny))
    monkeypatch.setenv('LICENSE_ALLOW_LIST', '[]')
    monkeypatch.setenv('LICENSE_OWN_PACKAGE', own)
    monkeypatch.delenv('GUARDRAIL_DEVIATIONS', raising=False)
    monkeypatch.delenv('GITHUB_STEP_SUMMARY', raising=False)
    return license_gate.main()


# label: packages, deny list, own package, whether the shared gate passes
SHARED: dict[str, tuple[list[Any] | None, list[str], str, bool]] = {
    'denied-id': ([pkg('a', 'AGPL-3.0-only')], ORG, '', False),
    'allowed-id': ([pkg('a', 'MIT')], ORG, '', True),
    'lgpl-is-not-gpl': ([pkg('a', 'LGPL-2.1-only')], [*ORG, 'GPL'], '', True),
    'only': ([pkg('a', 'GPL-2.0-only')], GPL2, '', False),
    'or-later-is-not-only': ([pkg('a', 'GPL-2.0-or-later')], GPL2, '', True),
    'plus-is-not-only': ([pkg('a', 'GPL-2.0+')], GPL2, '', True),
    'bare-id-covers-or-later': ([pkg('a', 'GPL-2.0-or-later')], [*ORG, 'GPL-2.0'], '', False),
    'or-with-a-clean-side': ([pkg('a', 'AGPL-3.0-only OR MIT')], ORG, '', True),
    'and': ([pkg('a', 'MIT AND BUSL-1.1')], ORG, '', False),
    'with-denied-id': (
        [pkg('a', 'GPL-2.0-only WITH Classpath-exception-2.0')],
        GPL2,
        '',
        False,
    ),
    'with-denied-exception': ([pkg('a', 'Apache-2.0 WITH Commons-Clause')], ORG, '', False),
    'license-ref': ([pkg('a', 'LicenseRef-GNU-AGPL-3.0')], ORG, '', False),
    'free-text': ([pkg('a', 'GNU AGPL-3.0 or later')], ORG, '', False),
    'concluded': ([pkg('a', 'MIT', 'SSPL-1.0')], ORG, '', False),
    'noassertion': ([pkg('a', 'NOASSERTION')], ORG, '', True),
    'empty-package-list': ([], ORG, '', True),
    'own-package': ([pkg('me', 'AGPL-3.0-only'), pkg('a', 'MIT')], ORG, 'me', True),
    'own-does-not-cover-others': ([pkg('me', 'MIT'), pkg('a', 'SSPL-1.0')], ORG, 'me', False),
    'own-absent': ([pkg('a', 'MIT')], ORG, 'me', False),
    'own-is-a-pattern': ([pkg('me', 'MIT')], ORG, 'm*', False),
    'own-not-named': ([pkg('me', 'AGPL-3.0-only')], ORG, '', False),
    'missing-sbom': (None, ORG, '', False),
}


@pytest.mark.parametrize('label', SHARED)
def test_the_verdict_equals_the_shared_gate(
    label: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The same SBOM and list pass or fail as in commondevops."""
    packages, deny, own, passes = SHARED[label]
    assert (gate(tmp_path, monkeypatch, packages, deny, own) == 0) is passes


def test_the_own_package_left_out_is_named(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The log and the job summary name the package (SC-LIC-005)."""
    summary = tmp_path / 'summary.md'
    sbom = tmp_path / 'sbom.json'
    sbom.write_text(json.dumps({'packages': [pkg('me', 'AGPL-3.0-only')]}), encoding='utf-8')
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_OWN_PACKAGE', 'me')
    monkeypatch.delenv('LICENSE_DENY_LIST', raising=False)
    monkeypatch.setenv('GITHUB_STEP_SUMMARY', str(summary))
    assert license_gate.main() == 0
    assert "left out the own package 'me'" in capsys.readouterr().out
    assert '`me`' in summary.read_text(encoding='utf-8')


@pytest.mark.parametrize(
    ('own', 'code', 'text'),
    [('me', 1, "'me' is not in the SBOM"), ('a,b', 2, 'one exact package name')],
    ids=['absent', 'pattern'],
)
def test_a_wrong_own_package_says_why(
    own: str,
    code: int,
    text: str,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The exit code and message are those of the shared gate."""
    assert gate(tmp_path, monkeypatch, [pkg('a', 'MIT')], own=own) == code
    assert text in capsys.readouterr().err


def test_the_workflow_passes_the_own_package() -> None:
    """Both triggers declare the input and the license step reads it (CI-045)."""
    text = WORKFLOW.read_text(encoding='utf-8')
    assert text.count('      license_own_package:\n') == 2
    assert 'LICENSE_OWN_PACKAGE: ${{ inputs.license_own_package }}' in text
