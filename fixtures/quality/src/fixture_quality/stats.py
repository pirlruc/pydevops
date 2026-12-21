"""Summary statistics over a sequence of numbers."""

from collections.abc import Sequence


def mean(values: Sequence[float]) -> float:
    """Return the arithmetic mean.

    Args:
        values: Numbers to average.

    Returns:
        The mean of ``values``.

    Raises:
        ValueError: If ``values`` is empty.
    """
    if not values:
        raise ValueError("mean of an empty sequence")
    return sum(values) / len(values)


def spread(values: Sequence[float]) -> float:
    """Return the distance between the largest and the smallest value.

    Args:
        values: Numbers to compare.

    Returns:
        ``max(values) - min(values)``, or 0.0 for an empty sequence.
    """
    if not values:
        return 0.0
    return max(values) - min(values)
