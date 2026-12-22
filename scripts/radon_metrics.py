"""Parse Radon cyclomatic complexity and maintainability index JSON payloads."""

from __future__ import annotations

from typing import Any

from scripts.quality_gates.jsonutil import parse_float_or_none


def _as_float(raw: Any) -> float | None:
    """Return a number or numeric string as float; ``bool`` and other types give ``None``."""
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        return float(raw)
    return parse_float_or_none(raw) if isinstance(raw, str) else None


def _mean(values: list[float]) -> float | None:
    """Arithmetic mean, or ``None`` for an empty list."""
    return sum(values) / len(values) if values else None


def as_complexity(v: Any) -> float | None:
    """Return a block complexity value as float, or ``None`` when absent."""
    return _as_float(v.get('complexity')) if isinstance(v, dict) else None


def _block_values(blocks: Any) -> list[float]:
    """Complexity values of one radon cc block list; a non-list gives no values."""
    if not isinstance(blocks, list):
        return []
    return [value for block in blocks if (value := as_complexity(block)) is not None]


def max_cc_in_block_list(blocks: Any) -> tuple[float, bool]:
    """Largest ``complexity`` in a radon cc block list, and whether any block had it."""
    present = _block_values(blocks)
    return (max(present), True) if present else (0.0, False)


def file_cc_maxima(data: dict[str, Any]) -> list[float]:
    """Collect per-file max CC values from Radon's JSON output."""
    return [max(values) for blocks in data.values() if (values := _block_values(blocks))]


def all_cc_values(data: dict[str, Any]) -> list[float]:
    """Collect every block complexity value from radon cc -j."""
    return [value for blocks in data.values() for value in _block_values(blocks)]


def cc_max(data: dict[str, Any]) -> float | None:
    """Maximum cyclomatic complexity across files."""
    maxima = file_cc_maxima(data)
    return max(maxima) if maxima else None


def cc_avg(data: dict[str, Any]) -> float | None:
    """Average cyclomatic complexity across all blocks."""
    return _mean(all_cc_values(data))


def mi_from_dict_entry(v: dict[str, Any]) -> float | None:
    """``mi`` field from a Radon MI object node."""
    return parse_float_or_none(str(v['mi'])) if 'mi' in v else None


def mi_value_from_entry(v: Any) -> float | None:
    """Parse a single radon mi file entry to a float MI, or None."""
    return mi_from_dict_entry(v) if isinstance(v, dict) else _as_float(v)


def collect_mi_values(data: dict[str, Any]) -> list[float]:
    """Gather numeric MI values from a radon mi -j mapping."""
    return [m for v in data.values() if (m := mi_value_from_entry(v)) is not None]


def mi_min(data: dict[str, Any]) -> float | None:
    """Minimum maintainability index across files."""
    values = collect_mi_values(data)
    return min(values) if values else None


def mi_avg(data: dict[str, Any]) -> float | None:
    """Average maintainability index across files."""
    return _mean(collect_mi_values(data))
