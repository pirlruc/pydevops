"""This repository sends its scan reports to a findings server (CI-071).

commondevops ``common-scan-upload.yml`` reads the artifacts that its ``pattern`` input names.
"""

from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import pytest
import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github' / 'workflows'


def _jobs(name: str) -> dict[str, Any]:
    return dict(yaml.safe_load((WORKFLOWS / name).read_text(encoding='utf-8'))['jobs'])


def _picked(pattern: str, artifact: str) -> bool:
    return any(fnmatch(artifact, glob) for glob in pattern.strip('{}').split(','))


@pytest.mark.parametrize(
    ('workflow', 'artifacts'),
    [
        (
            'devops-ci.yml',
            [
                'common-infra-lint-results',
                'common-secrets-sast-results',
                'scripts-audit-results',
            ],
        ),
        (
            'devops-scheduled.yml',
            [
                'common-secrets-sast-results',
                'published-ci-python-scan',
                'published-posture-alpine',
            ],
        ),
    ],
)
def test_the_upload_picks_the_reports(workflow: str, artifacts: list[str]) -> None:
    """Every report artifact of the run matches the pattern, and no other result uploads."""
    job = _jobs(workflow)['upload-scans']
    assert all(_picked(job['with']['pattern'], artifact) for artifact in artifacts)
    assert "vars.DEFECTDOJO_URL != ''" in job['if']
    assert job['permissions'] == {'contents': 'read', 'actions': 'read', 'id-token': 'write'}


@pytest.mark.parametrize('workflow', ['devops-ci.yml', 'devops-scheduled.yml'])
@pytest.mark.parametrize(
    'artifact',
    [
        'quality-bundle',
        'python-scripts-reports-gates-fixtures-flat-scripts-smoke',
        'python-scripts-reports-scheduled-fixtures-flat-scheduled-scripts',
    ],
)
def test_the_fixture_reports_stay_out(workflow: str, artifact: str) -> None:
    """The fixtures hold findings on purpose; they are not findings of this repository."""
    assert not _picked(_jobs(workflow)['upload-scans']['with']['pattern'], artifact)


def test_the_required_check_needs_the_upload() -> None:
    """CI-044: the aggregate needs every other job."""
    jobs = _jobs('devops-ci.yml')
    assert sorted(jobs['required']['needs']) == sorted(set(jobs) - {'required'})


def test_the_pip_audit_report_of_this_repository_is_kept() -> None:
    """The scripts job writes pip_audit.json, a name that the upload reads."""
    steps = _jobs('devops-ci.yml')['ci-scripts']['steps']
    upload = next(step for step in steps if step.get('name') == 'Keep the pip-audit report')
    assert upload['with'] == {
        'retention-days': 1,
        'name': 'scripts-audit-results',
        'path': '_ci_summary/pip_audit.json',
    }
