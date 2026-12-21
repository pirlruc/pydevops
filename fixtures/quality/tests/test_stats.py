"""Tests for fixture_quality.stats."""

import pytest

from fixture_quality import mean, spread


def test_mean_of_values() -> None:
    """The mean divides the sum by the count."""
    assert mean([1.0, 2.0, 6.0]) == 3.0


def test_mean_of_nothing_fails() -> None:
    """An empty sequence has no mean."""
    with pytest.raises(ValueError, match="empty"):
        mean([])


def test_spread() -> None:
    """The spread is max minus min, and 0.0 when empty."""
    assert spread([4.0, 1.0, 3.0]) == 3.0
    assert spread([]) == 0.0
