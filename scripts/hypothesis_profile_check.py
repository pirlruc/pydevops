#!/usr/bin/env python3
"""Check that a Hypothesis profile exists and is derandomized (PY-TEST-004).

Runs with the caller's Python, so it imports only the standard library and
Hypothesis. It loads ``<tests dir>/conftest.py``, where the caller registers the
profile, and prints ``ok: ...`` or ``error: ...``. Exit 0 means the profile
meets PY-TEST-004.

Usage: hypothesis_profile_check.py <profile> [tests dir]
"""

from __future__ import annotations

import contextlib
import importlib
import sys
from pathlib import Path


def _load_conftest(tests_dir: Path) -> str | None:
    """Import the caller's conftest so its profiles are registered; return an error or None."""
    if not (tests_dir / 'conftest.py').is_file():
        return f'no {tests_dir}/conftest.py registers the profile'
    sys.path.insert(0, str(tests_dir))
    try:
        # Standard output carries the result only, whatever the imports print.
        with contextlib.redirect_stdout(sys.stderr):
            importlib.import_module('conftest')
    except (ImportError, SyntaxError) as exc:
        return f'importing {tests_dir}/conftest.py failed: {exc}'
    return None


def check(profile: str, tests_dir: Path) -> str:
    """Return ``ok: ...`` when the profile is registered with derandomize=True, else ``error: ...``."""
    try:
        hypothesis = importlib.import_module('hypothesis')
        invalid_argument = importlib.import_module('hypothesis.errors').InvalidArgument
    except ImportError:
        return 'error: hypothesis is not installed in the test environment'

    problem = _load_conftest(tests_dir)
    if problem is not None:
        return f'error: {problem}'

    try:
        settings = hypothesis.settings.get_profile(profile)
    except invalid_argument:
        return f"error: profile '{profile}' is not registered in {tests_dir}/conftest.py"

    if not getattr(settings, 'derandomize', False):
        return f"error: profile '{profile}' does not set derandomize=True"
    return f"ok: profile '{profile}' is derandomized"


def main(argv: list[str]) -> int:
    """Print the check result and return 0 only when the profile is usable."""
    if len(argv) not in (2, 3):
        print('usage: hypothesis_profile_check.py <profile> [tests dir]', file=sys.stderr)
        return 2
    result = check(argv[1], Path(argv[2] if len(argv) == 3 else 'tests'))
    print(result)
    return 0 if result.startswith('ok:') else 1


if __name__ == '__main__':
    raise SystemExit(main(sys.argv))
