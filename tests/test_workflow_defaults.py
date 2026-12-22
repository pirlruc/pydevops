"""Workflow input defaults that the guardrails fix (PDO-GATEREAD-001)."""

from pathlib import Path

import yaml

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github' / 'workflows'


def test_typecheck_strict_defaults_to_true() -> None:
    """python-quality runs mypy --strict unless the caller opts out (PY-RUN-005, PDO-GATEREAD-001)."""
    wf = yaml.safe_load((WORKFLOWS / 'python-quality.yml').read_text(encoding='utf-8'))
    spec = wf[True]['workflow_call']['inputs']['typecheck_strict']
    assert spec['default'] is True
