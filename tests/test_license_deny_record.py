"""A caller deny list keeps the org entries, or a deviation records the drop (PDO-AUDIT22-001-T16)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import deviation_records
from scripts import license_gate

ORG = ['AGPL-3.0', 'SSPL-1.0', 'BUSL-1.1', 'Commons-Clause', 'CC-BY-NC']
WITHOUT_BUSL = ['AGPL-3.0', 'SSPL-1.0', 'Commons-Clause', 'CC-BY-NC']
WORKFLOW = Path(__file__).resolve().parent.parent / '.github' / 'workflows' / 'python-quality.yml'


def record(repo_value: str, key: str = 'license_deny_list', review: str = '2999-01-01') -> str:
    """Return one deviations file with the given ``repo_value`` text."""
    return (
        'deviations:\n  - id: SC-LIC-001\n'
        f'    key: {key}\n    org_default: {json.dumps(ORG)}\n    repo_value: {repo_value}\n'
        f'    approved_by: Engineering Lead\n    review: {review}\n'
    )


def gate(
    folder: Path, monkeypatch: pytest.MonkeyPatch, deny: list[str], deviations: str | None = None
) -> int:
    """Run ``main`` on a clean SBOM with the caller's deny list and deviations file."""
    sbom = folder / 'sbom.json'
    sbom.write_text('{"packages": [{"name": "a", "licenseDeclared": "MIT"}]}', encoding='utf-8')
    record_file = folder / 'guardrail-deviations.yml'
    if deviations is not None:
        record_file.write_text(deviations, encoding='utf-8')
    monkeypatch.setenv('SPDX_SBOM_PATH', str(sbom))
    monkeypatch.setenv('LICENSE_DENY_LIST', json.dumps(deny))
    monkeypatch.setenv('LICENSE_ALLOW_LIST', '[]')
    monkeypatch.setenv('GUARDRAIL_DEVIATIONS', str(record_file))
    return license_gate.main()


@pytest.mark.parametrize(
    'deny',
    [ORG, [*ORG, 'GPL-3.0'], ['agpl', 'sspl', 'busl', 'commons-clause', 'cc-by']],
    ids=['org', 'added', 'broader'],
)
def test_a_list_that_covers_the_org_list_needs_no_record(
    deny: list[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Adding entries, or naming more with a shorter entry, is stricter."""
    assert gate(tmp_path, monkeypatch, deny) == 0


@pytest.mark.parametrize(
    'deviations',
    [
        None,
        record(json.dumps(ORG)),
        record(json.dumps(WITHOUT_BUSL), key='license_allow_list'),
        record(json.dumps(WITHOUT_BUSL), review='2000-01-01'),
        record(''),
    ],
    ids=['no-file', 'records-another-list', 'other-key', 'expired', 'no-value'],
)
def test_a_dropped_org_entry_needs_its_record(
    deviations: str | None,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """The gate names the entry that no deviation drops."""
    assert gate(tmp_path, monkeypatch, WITHOUT_BUSL, deviations) == 1
    assert 'busl-1.1' in capsys.readouterr().err


def test_an_empty_list_drops_every_entry(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """``[]`` is not a way round the org list."""
    assert gate(tmp_path, monkeypatch, []) == 1


@pytest.mark.parametrize(
    'repo_value',
    [
        json.dumps(WITHOUT_BUSL),
        '[AGPL-3.0, SSPL-1.0]  # a shorter record',
        '\n      - AGPL-3.0\n      - "SSPL-1.0"  # kept\n      - CC-BY-NC',
        '\n    - AGPL-3.0\n    - Commons-Clause',
        '[]',
    ],
    ids=['flow', 'comment', 'block', 'block-at-field-indent', 'empty'],
)
def test_the_recorded_list_is_accepted(
    repo_value: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A caller list that holds at least the recorded entries passes."""
    assert gate(tmp_path, monkeypatch, WITHOUT_BUSL, record(repo_value)) == 0


def test_a_list_line_under_no_field_adds_nothing() -> None:
    """A stray item does not extend the recorded value of a field that has one."""
    found = deviation_records.entries(
        'deviations:\n  - key: license_deny_list\n    repo_value: "[]"\n      - stray\n'
    )
    assert found == [{'key': 'license_deny_list', 'repo_value': '[]'}]


def test_an_unreadable_org_list_fails(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the org list nothing can be compared (CI-022)."""
    monkeypatch.setenv('LICENSE_THRESHOLDS_PATH', str(tmp_path / 'absent.yml'))
    assert gate(tmp_path, monkeypatch, ORG) == 2


def test_the_workflow_names_the_deviations_file_of_the_caller() -> None:
    """The gates run in the DevOps checkout, so the path is absolute."""
    text = WORKFLOW.read_text(encoding='utf-8')
    assert 'GUARDRAIL_DEVIATIONS: ${{ github.workspace }}/docs/guardrail-deviations.yml' in text
