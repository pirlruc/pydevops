"""Leave the caller's own package out of the license gate (SC-LIC-004, SC-LIC-005).

The name is matched exactly, as ``license_gate.py`` of commondevops does.
"""

from __future__ import annotations

import os
import re
from typing import Any

# A character of a glob, a regular expression, or a list. The input is one exact name.
_NOT_IN_A_NAME = re.compile(r'[\s,*?\[\]{}()|^$\\]')


def is_exact_name(own: str) -> bool:
    """Return whether ``own`` is empty or one package name, not a pattern or a list."""
    return _NOT_IN_A_NAME.search(own) is None


def without_own_package(packages: list[Any], own: str) -> list[Any] | None:
    """Return the packages without ``own``, or None when none has that name.

    The name goes to the log and to the job summary.

    Args:
        packages: The SPDX package records.
        own: Exact package name of the caller.

    Returns:
        The other packages, or None.
    """
    rest = [pkg for pkg in packages if not (isinstance(pkg, dict) and pkg.get('name') == own)]
    if len(rest) == len(packages):
        return None
    print(f'license_gate: left out the own package {own!r}')
    if summary := os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(summary, 'a', encoding='utf-8') as out:
            out.write(f'License gate left out the own package `{own}`.\n')
    return rest
