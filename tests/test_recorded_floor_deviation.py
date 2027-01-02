"""A recorded MI floor below the profile needs a deviation entry (PDO-AUDIT22-001-T4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import scripts_floors

PROFILE = """statement_coverage: 95
branch_coverage: 95
doc_coverage: 95
max_cyclomatic_complexity: 8
avg_cyclomatic_complexity: 5
min_maintainability_index: 40
avg_maintainability_index: 60
"""
ENTRY = {
    'id': 'PY-CPLX-002',
    'why': '"one long module"',
    'owner': 'o',
    'approved_by': 'Engineering Lead',
    'epic': 'X-001',
    'review': '2999-01-01',
    'key': 'min_maintainability_index',
    'org_default': '40',
    'repo_value': '30  # lowest module',
}


def entry(**changes: str | None) -> str:
    """Return one deviations file; a None value drops the field."""
    fields = {**ENTRY, **changes}
    lines = [f'{name}: {value}' for name, value in fields.items() if value is not None]
    return 'deviations:\n  - ' + '\n    '.join(lines) + '\n'


def check(folder: Path, recorded: str, deviations: str | None) -> int:
    """Run ``main`` on one module with MI 70 and a recorded floor."""
    summary = {'covered_lines': 1, 'num_statements': 1, 'covered_branches': 0, 'num_branches': 0}
    files = {
        'profile.yml': PROFILE,
        'coverage.json': json.dumps({'files': {'scripts/a.py': {'summary': summary}}}),
        'cc.json': json.dumps({'scripts/a.py': []}),
        'mi.json': json.dumps({'scripts/a.py': {'mi': 70.0}}),
    }
    if deviations is not None:
        files['deviations.yml'] = deviations
    for name, text in files.items():
        (folder / name).write_text(text, encoding='utf-8')
    return scripts_floors.main(
        [
            str(folder / 'coverage.json'),
            *('--cc', str(folder / 'cc.json'), '--mi', str(folder / 'mi.json')),
            *('--profile', str(folder / 'profile.yml')),
            *('--deviations', str(folder / 'deviations.yml')),
            *('--recorded-mi', f'scripts/a.py={recorded}'),
        ]
    )


@pytest.mark.parametrize(
    'deviations',
    [
        None,
        'deviations: []\n',
        entry(key='statement_coverage'),
        entry(repo_value='35'),
        entry(repo_value='low'),
        entry(repo_value=None),
        entry(approved_by=None),
        entry(review='2000-01-01'),
        entry(review='soon'),
        'deviations:\n  - id: PY-CPLX-002\n  - key: min_maintainability_index\n'
        '    repo_value: 30\n    approved_by: x\n',
    ],
)
def test_a_floor_below_the_profile_needs_its_record(
    deviations: str | None, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """No entry, another key, a higher value or an expired entry records nothing."""
    assert check(tmp_path, '30', deviations) == 1
    assert 'docs/guardrail-deviations.yml' in capsys.readouterr().out


@pytest.mark.parametrize(
    ('recorded', 'deviations'),
    [
        ('30', entry()),
        ('35', entry()),
        ('30', entry(review="'2999-01-01'", repo_value='"25"')),
        ('40', None),
        ('50', None),
    ],
)
def test_a_recorded_or_stricter_floor_is_accepted(
    recorded: str, deviations: str | None, tmp_path: Path
) -> None:
    """A floor at or above the record, or at or above the profile, passes."""
    assert check(tmp_path, recorded, deviations) == 0
