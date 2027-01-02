"""Read docs/guardrail-deviations.yml for a floor that a deviation records (PDO-AUDIT22-001-T4).

The gate tools of a caller need no YAML library, so this reads the flat list of
the guardrails schema itself. Anything it cannot read records nothing, and the
gate keeps the profile floor.
"""

from __future__ import annotations

import datetime as dt
import re
from collections.abc import Sequence
from pathlib import Path

_ITEM = re.compile(r'^(\s*-\s+)')
_FIELD = re.compile(r'^([a-z_]+):\s+(.*?)(?:\s+#.*)?\s*$')


def entries(text: str) -> list[dict[str, str]]:
    """Return the fields of each list item; a deeper line belongs to no field."""
    found: list[dict[str, str]] = []
    indent = 0
    for line in text.splitlines():
        item = _ITEM.match(line)
        if item:
            indent = len(item.group(1))
            found.append({})
            line = ' ' * indent + line[indent:]
        field = _FIELD.match(line[indent:]) if line[:indent].isspace() else None
        if field and found:
            found[-1].setdefault(field.group(1), field.group(2).strip('\'"'))
    return found


def _records(entry: dict[str, str], key: str, floor: float, today: dt.date) -> bool:
    """Whether one approved, unexpired entry allows ``floor`` for ``key``."""
    if entry.get('key') != key or not entry.get('approved_by'):
        return False
    try:
        lowest = float(entry.get('repo_value', ''))
        review = dt.date.fromisoformat(entry.get('review', ''))
    except ValueError:
        return False
    return floor >= lowest and review >= today


def unrecorded(
    floors: Sequence[tuple[str, float]], path: Path, key: str, profile_floor: float
) -> list[str]:
    """Return one message per floor below the profile that no deviation records.

    Args:
        floors: Module path and its floor.
        path: The deviations file of the caller; a missing file records nothing.
        key: Threshold key of the floor.
        profile_floor: Floor of the profile; a floor at or above it needs no record.

    Returns:
        The messages.
    """
    records = entries(path.read_text(encoding='utf-8')) if path.is_file() else []
    today = dt.datetime.now(dt.UTC).date()
    return [
        f'PY-CPLX-002: {name}: floor {floor:g} is below {key} {profile_floor:g}, and '
        f'docs/guardrail-deviations.yml has no approved, unexpired entry with key {key} '
        f'and a repo_value of {floor:g} or lower'
        for name, floor in floors
        if floor < profile_floor and not any(_records(e, key, floor, today) for e in records)
    ]
