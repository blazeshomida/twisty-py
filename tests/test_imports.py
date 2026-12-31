"""Smoke tests for the installed public package."""

import twisty.puzzle
from twisty import puzzle


def test_puzzle_namespace() -> None:
    assert puzzle is twisty.puzzle
    assert puzzle.__name__ == "twisty.puzzle"
