"""Tests for greet."""

import pytest

from greet import greet, main


def test_greet_names_the_person() -> None:
    """A name is trimmed and greeted."""
    assert greet(" Ada ") == "Hello, Ada"


def test_greet_blank_greets_everyone() -> None:
    """A blank name greets everyone."""
    assert greet("  ") == "Hello, everyone"


def test_main_prints_the_greeting(capsys: pytest.CaptureFixture[str]) -> None:
    """The names given are greeted together."""
    assert main(["Ada", "Lovelace"]) == 0
    assert capsys.readouterr().out == "Hello, Ada Lovelace\n"
