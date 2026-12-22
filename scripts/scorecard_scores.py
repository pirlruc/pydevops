"""Score helpers for the Scorecard summary: normalize, average, and threshold."""

from __future__ import annotations

from typing import Any, TypeGuard


def _is_real_number(v: object) -> TypeGuard[int | float]:
    """True for int/float values only (exclude bool)."""
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _non_negative_score_value(v: object) -> float | None:
    """Normalize numeric score values; return None for invalid/negative."""
    if not _is_real_number(v):
        return None
    x = float(v)
    return x if x >= 0 else None


def _aggregate_overall_score(data: dict[str, Any]) -> float | None:
    """Extract score from aggregateScore.overall.score when present."""
    agg = data.get('aggregateScore')
    if not isinstance(agg, dict):
        return None
    overall = agg.get('overall')
    if not isinstance(overall, dict):
        return None
    return _non_negative_score_value(overall.get('score'))


def _checks(data: dict[str, Any]) -> list[dict[str, Any]]:
    """Return normalized check dicts from Scorecard JSON payload."""
    raw = data.get('checks')
    if not isinstance(raw, list):
        return []
    return [c for c in raw if isinstance(c, dict)]


def _overall_score(data: dict[str, Any], checks: list[dict[str, Any]]) -> float | None:
    """Compute aggregate score using check mean, top-level score, or aggregate fallback."""
    scores = [x for c in checks if (x := _non_negative_score_value(c.get('score'))) is not None]
    if scores:
        return sum(scores) / len(scores)
    top = _non_negative_score_value(data.get('score'))
    if top is not None:
        return top
    return _aggregate_overall_score(data)


def _needs_action(
    checks: list[dict[str, Any]], overall: float | None, threshold: float = 6.0
) -> bool:
    """True when aggregate/check score is below review threshold."""
    if overall is not None and overall < threshold:
        return True
    for c in checks:
        sc = _non_negative_score_value(c.get('score'))
        if sc is not None and sc < threshold:
            return True
    return False
