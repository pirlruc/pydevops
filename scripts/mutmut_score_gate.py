#!/usr/bin/env python3
"""Fail CI when Mutmut mutation score (killed / (killed + survived)) is below a floor.

The floor is ``mutation_score_min`` in the caller profile (``MUTMUT_PROFILE``,
default ``docs/guardrails/python/profile.thresholds.yml``). ``MUTMUT_MIN_SCORE``
may only make it stricter.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from scripts.org_thresholds import parse_threshold_yaml


def _score_from_stats(data: dict[str, object]) -> tuple[float, int, int] | None:
    """Return (score_percent, killed, survived) or None if not computable."""
    killed = data.get('killed')
    survived = data.get('survived')
    # bool is a subclass of int, and it is no mutant count.
    if type(killed) is not int or type(survived) is not int:
        return None

    denom = killed + survived
    if denom <= 0:
        return None

    return 100.0 * killed / denom, killed, survived


def _load_stats_root(path: Path) -> dict[str, Any] | None:
    """Load mutmut CI stats JSON; return dict or None on failure (message to stderr)."""
    if not path.is_file():
        print(f'mutmut score gate: missing stats file {path}', file=sys.stderr)
        return None

    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        print(f'mutmut score gate: invalid JSON in {path}: {exc}', file=sys.stderr)
        return None

    if not isinstance(data, dict):
        print('mutmut score gate: stats root must be a JSON object', file=sys.stderr)
        return None

    return data


def _exit_for_score(score: float, min_score: float) -> int:
    """Return 0 if score meets floor, else 1."""
    if score < min_score:
        print(
            f'mutmut score gate: FAILED (score {score:.2f}% < {min_score})',
            file=sys.stderr,
        )
        return 1

    return 0


_PROFILE_KEY = 'mutation_score_min'
_DEFAULT_PROFILE = 'docs/guardrails/python/profile.thresholds.yml'


def _parse_percent(label: str, raw: str) -> float | None:
    """Parse a 0-100 percentage; print why to stderr and return None when invalid."""
    try:
        val = float(raw)
    except ValueError:
        print(f'mutmut score gate: {label} must be a number, got {raw!r}', file=sys.stderr)
        return None

    if val != val:  # NaN
        print(f'mutmut score gate: {label} must not be NaN', file=sys.stderr)
        return None

    if val < 0.0 or val > 100.0:
        print(f'mutmut score gate: {label} must be between 0 and 100, got {val}', file=sys.stderr)
        return None

    return val


def _profile_floor(path: Path) -> float | None:
    """Read mutation_score_min from the caller profile; fail closed (CI-022)."""
    if not path.is_file():
        print(f'mutmut score gate: missing profile {path}', file=sys.stderr)
        return None

    floors = parse_threshold_yaml(path.read_text(encoding='utf-8'))
    if _PROFILE_KEY not in floors:
        print(f'mutmut score gate: {path} has no {_PROFILE_KEY} value', file=sys.stderr)
        return None

    return _parse_percent(f'{_PROFILE_KEY} in {path}', str(floors[_PROFILE_KEY]))


def _required_score() -> float | None:
    """Return the floor: the profile value, or a stricter MUTMUT_MIN_SCORE (PDO-MUT-001)."""
    profile = Path(os.environ.get('MUTMUT_PROFILE', _DEFAULT_PROFILE))
    floor = _profile_floor(profile)
    if floor is None:
        return None

    raw = os.environ.get('MUTMUT_MIN_SCORE', '').strip()
    if not raw:
        return floor

    override = _parse_percent('MUTMUT_MIN_SCORE', raw)
    if override is not None and override < floor:
        print(
            f'mutmut score gate: MUTMUT_MIN_SCORE {override} is below the profile floor '
            f'{floor} in {profile}. Lowering a gate needs a recorded deviation in the profile.',
            file=sys.stderr,
        )
        return None

    return override


def main() -> int:
    """Read mutmut-cicd-stats.json and exit 1 if the score is below the required floor."""
    raw_path = os.environ.get('MUTMUT_CICD_STATS', 'mutants/mutmut-cicd-stats.json')
    path = Path(raw_path)
    min_score = _required_score()
    if min_score is None:
        return 1

    root = _load_stats_root(path)
    if root is None:
        return 1

    parsed = _score_from_stats(root)
    if parsed is None:
        print(
            'mutmut score gate: need integer killed/survived with killed+survived > 0',
            file=sys.stderr,
        )
        return 1

    score, killed, survived = parsed
    print(
        f'Mutmut mutation score: {score:.2f}% '
        f'(killed={killed}, survived={survived}, required_min={min_score})',
    )
    return _exit_for_score(score, min_score)


if __name__ == '__main__':
    raise SystemExit(main())
