"""Read docs/guardrail-deviations.yml for a value that a deviation records (PDO-AUDIT22-001).

The gate tools of a caller need no YAML library, so this reads the flat list of
the guardrails schema itself. Anything it cannot read records nothing, and the
gate keeps the org value. A record counts when it names the profile key in
``key``, has ``approved_by``, and its ``review`` date has not passed.
"""

from __future__ import annotations

import datetime as dt
import os
import re
from collections.abc import Sequence
from pathlib import Path

_ITEM = re.compile(r'^(\s*)-\s+')
_FIELD = re.compile(r'^([a-z_]+):(?:\s+(.*?))??(?:\s+#.*)?\s*$')
_BLOCK_ITEM = re.compile(r'^\s*-\s+(.*?)(?:\s+#.*)?\s*$')


def _add_line(entry: dict[str, str], line: str, indent: int, last: str) -> str:
    """Add one line of a list item to ``entry``; return the key that a block list belongs to."""
    block = _BLOCK_ITEM.match(line)
    if block:
        if last:
            entry[last] = f'{entry[last]},{block.group(1)}'.lstrip(',')
        return last
    field = _FIELD.match(line[indent:]) if line[:indent].isspace() else None
    if not field:
        return last
    entry.setdefault(field.group(1), (field.group(2) or '').strip('\'"'))
    return field.group(1) if not field.group(2) else ''


def entries(text: str) -> list[dict[str, str]]:
    """Return the fields of each item of the outer list; a block list joins its key with commas."""
    found: list[dict[str, str]] = []
    base = indent = None
    last = ''
    for line in text.splitlines():
        item = _ITEM.match(line)
        if item and (base is None or len(item.group(1)) <= base):
            base, indent, last = len(item.group(1)), item.end(), ''
            found.append({})
            line = ' ' * indent + line[indent:]
        if indent is not None:
            last = _add_line(found[-1], line, indent, last)
    return found


def list_items(value: str) -> list[str]:
    """Return the entries of a ``repo_value`` that is a list, as lowercase text."""
    parts = (part.strip().strip('\'"').strip() for part in value.strip('[]').split(','))
    return [part.lower() for part in parts if part]


def _current(entry: dict[str, str], key: str, today: dt.date) -> bool:
    """Whether one approved, unexpired entry records ``key`` with a value."""
    if entry.get('key') != key or not entry.get('approved_by') or not entry.get('repo_value'):
        return False
    try:
        return dt.date.fromisoformat(entry.get('review', '')) >= today
    except ValueError:
        return False


def recorded_values(path: Path, key: str) -> list[str]:
    """Return each ``repo_value`` that a current entry of ``path`` records for ``key``."""
    if not path.is_file():
        return []
    today = dt.datetime.now(dt.UTC).date()
    found = entries(path.read_text(encoding='utf-8'))
    return [entry['repo_value'] for entry in found if _current(entry, key, today)]


def caller_deviations() -> Path:
    """Return the file that ``GUARDRAIL_DEVIATIONS`` names; unset records nothing.

    There is no default: the gates run in the DevOps checkout, whose own file
    must not count for a caller.
    """
    return Path(os.environ.get('GUARDRAIL_DEVIATIONS', ''))


def _number(text: str) -> float | None:
    """Return a recorded number, or None for text that is no number."""
    try:
        return float(text)
    except ValueError:
        return None


def recorded_numbers(path: Path, key: str) -> list[float]:
    """Return the numbers that current entries record for ``key``."""
    return [n for value in recorded_values(path, key) if (n := _number(value)) is not None]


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
    records = recorded_numbers(path, key)
    return [
        f'PY-CPLX-002: {name}: floor {floor:g} is below {key} {profile_floor:g}, and '
        f'docs/guardrail-deviations.yml has no approved, unexpired entry with key {key} '
        f'and a repo_value of {floor:g} or lower'
        for name, floor in floors
        if floor < profile_floor and not any(floor >= lowest for lowest in records)
    ]
