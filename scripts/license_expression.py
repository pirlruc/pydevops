"""Read SPDX license expressions for the license gate (SC-LIC-001).

A caller gives a check that names what is wrong with one license id. The result
holds what the expression cannot avoid: every part of ``A AND B`` counts, and
``A OR B`` passes when one side has nothing wrong. The matching follows the
commondevops ``license_gate.py``.
"""

from __future__ import annotations

import re
from collections.abc import Callable

Problems = Callable[[str], set[str]]
_TOKEN = re.compile(r'[()]|[^\s()]+')
_OPERATORS = ('(', ')', 'AND', 'OR', 'WITH')


def _atom(tokens: list[str], problems: Problems) -> set[str]:
    """Read one id, with its exception, or a group in parentheses."""
    token = tokens.pop(0)
    if token == '(':
        found = _either(tokens, problems)
        if tokens.pop(0) != ')':
            raise ValueError('a group does not close')
        return found
    if token in _OPERATORS:
        raise ValueError(f'{token} is no license id')
    if tokens[:1] == ['WITH']:
        token = f'{token} {tokens.pop(0)} {tokens.pop(0)}'
    return problems(token)


def _both(tokens: list[str], problems: Problems) -> set[str]:
    """Read ``A AND B``. Every problem counts."""
    found = _atom(tokens, problems)
    while tokens[:1] == ['AND']:
        del tokens[0]
        found |= _atom(tokens, problems)
    return found


def _either(tokens: list[str], problems: Problems) -> set[str]:
    """Read ``A OR B``. One side without a problem can be chosen."""
    sides = [_both(tokens, problems)]
    while tokens[:1] == ['OR']:
        del tokens[0]
        sides.append(_both(tokens, problems))
    return set().union(*sides) if all(sides) else set()


def unavoidable(expression: str, problems: Problems) -> set[str] | None:
    """Return what ``expression`` cannot avoid, or None when it is no SPDX expression."""
    tokens = _TOKEN.findall(expression)
    try:
        found = _either(tokens, problems)
    except (IndexError, ValueError):
        return None
    return None if tokens else found


def names(entry: str, text: str) -> bool:
    """Return whether one lowercase deny entry names a license id of ``text``.

    The entry is a whole id, or the start of one before a suffix: ``agpl-3.0``
    covers ``AGPL-3.0-only``, and ``gpl`` does not cover ``LGPL-2.1``. A
    ``LicenseRef-`` id is free text that joins words with "-", so an entry can
    start after any of them.
    """
    low = text.lower()
    inside = 'a-z0-9' if 'licenseref-' in low else 'a-z0-9.-'
    return re.search(rf'(?<![{inside}]){re.escape(entry)}(?![a-z0-9])', low) is not None


def starts_with(entry: str, term: str) -> bool:
    """Return whether one license id is the lowercase allow entry, with or without a suffix."""
    return re.match(rf'{re.escape(entry)}(?![a-z0-9])', term.lower()) is not None


def denied(expression: str, deny: list[str]) -> set[str]:
    """Return the deny entries that one license field cannot avoid.

    Text that is no SPDX expression offers no choice, so all of it is searched.
    """

    def problems(term: str) -> set[str]:
        return {entry for entry in deny if names(entry, term)}

    found = unavoidable(expression, problems)
    return problems(expression) if found is None else found


def allowed(expression: str, allow: list[str]) -> bool:
    """Return whether the allow list covers one license field.

    Text that is no SPDX expression is not covered.
    """

    def problems(term: str) -> set[str]:
        return set() if any(starts_with(entry, term) for entry in allow) else {term}

    return unavoidable(expression, problems) == set()
