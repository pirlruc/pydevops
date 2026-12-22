"""Detect drift between workflow ``uses:`` refs and the Actions pin manifest."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import TypedDict


_USES = re.compile(r'uses:\s*([^\n]+)')


class PinEntry(TypedDict):
    """Action pin entry for SHA-pinned workflows with version comment."""

    tag: str
    sha: str


def _tag_sha_pair(value: object) -> tuple[str, str] | None:
    """Return ``(tag, sha)`` from a mapping value, else None."""
    if not isinstance(value, dict):
        return None
    tag = value.get('tag')
    sha = value.get('sha')
    if not isinstance(tag, str) or not isinstance(sha, str):
        return None
    return tag, sha


def _is_sha_ref(ref: str) -> bool:
    """Return True when ``ref`` is a full 40-char lowercase/uppercase hex SHA."""
    return re.fullmatch(r'[0-9a-fA-F]{40}', ref) is not None


def _split_uses_spec_and_comment(spec_and_comment: str) -> tuple[str, str]:
    """Split ``uses`` RHS into ``spec`` and optional trailing comment text."""
    spec, _, comment = spec_and_comment.partition('#')
    return spec.strip(), comment.strip()


def _split_action_ref(spec: str) -> tuple[str, str] | None:
    """Split ``owner/repo@ref`` into action name and ref."""
    if '@' not in spec or spec.startswith(('./', '../')):
        return None
    head, _, tail = spec.rpartition('@')
    return head, tail


def _drift_for_structured_pin(
    path: Path, name: str, have: str, comment: str, pin: PinEntry
) -> str | None:
    """Validate one structured ``{tag, sha}`` pin entry against a uses spec."""
    if not _is_sha_ref(have):
        return f'{path}: {name}@{have} must be pinned to a 40-char commit SHA'
    want_sha = pin['sha']
    if have.lower() != want_sha.lower():
        return f'{path}: {name}@{have} expected @{want_sha}'
    want_tag = pin['tag']
    if not comment:
        return f"{path}: {name}@{have} should keep a trailing version comment like '# {want_tag}'"
    if want_tag not in comment:
        return f"{path}: {name}@{have} should include '{want_tag}' in trailing comment"
    return None


def _uses_spec_drift(
    path: Path, spec_and_comment: str, pins: dict[str, str | PinEntry]
) -> str | None:
    """Return an error line when ``uses`` entry drifts from policy; else None."""
    spec, comment = _split_uses_spec_and_comment(spec_and_comment)
    action_ref = _split_action_ref(spec)
    if action_ref is None:
        return None
    name, have = action_ref
    pin = pins.get(name)
    if pin is None:
        return None

    if isinstance(pin, str):
        return None if have == pin else f'{path}: {name}@{have} expected @{pin}'
    return _drift_for_structured_pin(path, name, have, comment, pin)


def _check_file(path: Path, pins: dict[str, str | PinEntry]) -> list[str]:
    """Return human-readable drift messages for any ``uses:`` in ``path`` that disagrees with ``pins``."""
    text = path.read_text(encoding='utf-8')
    msgs = (_uses_spec_drift(path, m.group(1).strip(), pins) for m in _USES.finditer(text))
    return [msg for msg in msgs if msg is not None]


def _run_check(files: list[Path], pins: dict[str, str | PinEntry]) -> None:
    """Exit with code 1 if any file has a ``uses:`` ref that does not match ``pins``."""
    all_errs = [err for f in files for err in _check_file(f, pins)]
    if all_errs:
        sys.stderr.write('\n'.join(all_errs) + '\n')
        raise SystemExit(1)
