import json
from pathlib import Path
from typing import TypedDict

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from twisty.notation import Algorithm, ParseError


class ValidCase(TypedDict):
    source: str
    canonical: str
    inverse: str
    expanded: str
    action_count: int
    upstream: str


class InvalidCase(TypedDict):
    source: str
    code: str
    offset: int


_FIXTURES = Path(__file__).resolve().parents[3] / "spec" / "fixtures" / "notation"


def _valid_cases() -> list[ValidCase]:
    data: list[ValidCase] = json.loads((_FIXTURES / "valid.json").read_text(encoding="utf-8"))
    return data


def _invalid_cases() -> list[InvalidCase]:
    data: list[InvalidCase] = json.loads((_FIXTURES / "invalid.json").read_text(encoding="utf-8"))
    return data


@pytest.mark.parametrize("case", _valid_cases(), ids=lambda c: repr(c["source"]))
def test_valid_fixture(case: ValidCase) -> None:
    algorithm = Algorithm.parse(case["source"])
    assert str(algorithm) == case["canonical"]
    assert str(algorithm.inverse()) == case["inverse"]
    assert str(algorithm.expand()) == case["expanded"]
    assert algorithm.action_count == case["action_count"]
    assert Algorithm.parse(str(algorithm)) == algorithm
    assert algorithm.inverse().inverse() == algorithm


@pytest.mark.parametrize("case", _invalid_cases(), ids=lambda c: repr(c["source"]))
def test_invalid_fixture(case: InvalidCase) -> None:
    with pytest.raises(ParseError) as caught:
        Algorithm.parse(case["source"])
    assert caught.value.code == case["code"]
    assert caught.value.offset == case["offset"]


def test_multiline_position() -> None:
    with pytest.raises(ParseError) as caught:
        Algorithm.parse("R\r\n  @")
    error = caught.value
    assert (error.offset, error.line, error.column) == (5, 2, 3)


@pytest.mark.parametrize(
    ("source", "code"),
    [
        ("(" * 65 + "R" + ")" * 65, "depth_limit"),
        (" " * 1_000_001, "source_limit"),
        ("R " * 100_001, "node_limit"),
        ("R" + "9" * 10_000, "integer_limit"),
    ],
)
def test_resource_limits(source: str, code: str) -> None:
    with pytest.raises(ParseError) as caught:
        Algorithm.parse(source)
    assert caught.value.code == code


def test_maximum_depth_and_integer() -> None:
    assert Algorithm.parse("(" * 64 + "R" + ")" * 64).action_count == 1
    assert Algorithm.parse("(R)2147483647").action_count == 2147483647


# Fuzz syntax rather than only generating well-formed ASTs. Any successful parse
# must round-trip; a rejected string must expose a bounded diagnostic.
@given(st.text(alphabet="RUwxyz_1230+-'[](),:/ .\t\r\n\u2019\u2032\u00a0", max_size=80))
@settings(max_examples=500, derandomize=True, deadline=None)
def test_parser_fuzz(source: str) -> None:
    try:
        algorithm = Algorithm.parse(source)
    except ParseError as error:
        assert 0 <= error.offset <= len(source)
        assert error.line >= 1
        assert error.column >= 1
    else:
        assert Algorithm.parse(str(algorithm)) == algorithm
        assert algorithm.inverse().inverse() == algorithm
