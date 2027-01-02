"""Parse a number from text. It imports nothing of ``scripts``, so any module can use it."""

from __future__ import annotations


def parse_float_or_none(s: str) -> float | None:
    """Parse string to float or None on failure."""
    try:
        return float(s)
    except ValueError:
        return None
