"""Parse the score and reason out of a Scorecard SARIF result message."""

from __future__ import annotations

import re
from typing import Any


_SCORE_PREFIX = re.compile(r'^score is (-?\d+):\s*')


_REMEDIATION_CUTS = ('\nClick Remediation', '\nClick remediation')


def _message_text(res: dict[str, Any]) -> str:
    """Return the SARIF result message text as a string."""
    msg_obj = res.get('message')
    text = msg_obj.get('text', '') if isinstance(msg_obj, dict) else ''
    return text if isinstance(text, str) else str(text)


def _score_and_reason(text: str) -> tuple[int, str]:
    """Split ``score is N: reason`` text; the score is -1 when absent."""
    m = _SCORE_PREFIX.match(text)
    score = int(m.group(1)) if m else -1
    reason = text[m.end() :].strip() if m else text.strip()
    for cut in _REMEDIATION_CUTS:
        if cut in reason:
            reason = reason.split(cut, 1)[0].strip()
    return score, reason
