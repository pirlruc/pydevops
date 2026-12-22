"""Every upload in the workflows keeps its artifact no longer than CI-041 allows.

The CI profile of the guardrails sets ``actions_artifact_retention_days: 1``.
The mutmut results went back from 1 to 7 days once before (PDO-QUOTA-001,
PDO-RETAIN-001), so a test holds the value. The shared policy check for every
reusable workflow is proposed in commondevops (CMN-RETAINPOL-001).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github' / 'workflows'
# actions_artifact_retention_days of the CI profile in the pinned guardrails
# (1.23.0). Update it with a guardrails bump that changes the key.
MAX_RETENTION_DAYS = 1
UPLOAD_ACTION = 'actions/upload-artifact@'


def _uploads() -> list[tuple[str, str, Any]]:
    """List every upload-artifact step as (workflow, job, retention-days)."""
    found: list[tuple[str, str, Any]] = []
    for path in sorted(WORKFLOWS.glob('*.yml')):
        doc = yaml.safe_load(path.read_text(encoding='utf-8'))
        for job_name, job in (doc.get('jobs') or {}).items():
            for step in job.get('steps') or []:
                if str(step.get('uses', '')).startswith(UPLOAD_ACTION):
                    found.append(
                        (path.name, job_name, (step.get('with') or {}).get('retention-days'))
                    )
    return found


def test_uploads_exist() -> None:
    """The scan finds uploads, so the retention test checks something (CI-035)."""
    assert _uploads()


def test_every_upload_sets_retention_within_the_profile() -> None:
    """Each upload sets retention-days, at most the CI-041 value."""
    bad = [
        f'{wf} {job}: retention-days={days!r}'
        for wf, job, days in _uploads()
        if not isinstance(days, int) or days > MAX_RETENTION_DAYS
    ]
    assert not bad, 'CI-041 retention exceeded or unset: ' + '; '.join(bad)
