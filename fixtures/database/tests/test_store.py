"""The tests need the database of compose.yaml."""

from collections.abc import Iterator

import pytest
from fixture_database.store import total
from pg8000.native import Connection


@pytest.fixture(name="connection")
def fixture_connection() -> Iterator[Connection]:
    """Open a transaction that is rolled back."""
    connection = Connection("postgres", password="fixture", host="127.0.0.1", port=55432)
    connection.run("BEGIN")
    yield connection
    connection.run("ROLLBACK")
    connection.close()


def test_total_takes_the_discount_from_each_price(connection: Connection) -> None:
    """A price below the discount counts as zero."""
    assert total(connection, [5, 3, 1], 2) == 4


def test_no_price_is_zero(connection: Connection) -> None:
    """The sum of no row is null in SQL."""
    assert total(connection, [], 2) == 0
