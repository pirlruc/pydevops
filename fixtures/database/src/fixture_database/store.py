"""Totals that Postgres computes."""

from pg8000.native import Connection


def total(connection: Connection, prices: list[int], discount: int) -> int:
    """Return the sum of the prices above a discount, less the discount for each.

    Args:
        connection: Open database connection.
        prices: Whole prices.
        discount: Amount that each price loses. A smaller price counts as zero.

    Returns:
        The sum that the database computed.
    """
    connection.run("CREATE TEMP TABLE price (amount integer) ON COMMIT DROP")
    for price in prices:
        connection.run("INSERT INTO price VALUES (:amount)", amount=max(price - discount, 0))
    [[found]] = connection.run("SELECT coalesce(sum(amount), 0) FROM price")
    return int(found)
