"""Verify the portable, synthetic mathematics vectors through the public API."""

import json
from operator import methodcaller
from pathlib import Path
from typing import Literal, TypedDict

import pytest

from . import Domain, Orbit, OrbitState, OrbitTransformation, State, Transformation


class OrbitData(TypedDict):
    name: str
    num_pieces: int
    num_orientations: int


class DomainData(TypedDict):
    coordinate_id: str
    orbits: list[OrbitData]


class StateData(TypedDict):
    pieces: list[int]
    orientation: list[int]


class TransformationData(TypedDict):
    permutation: list[int]
    orientation_delta: list[int]


class PowerData(TypedDict):
    exponent: str
    transformation: list[TransformationData]


class ExpectedData(TypedDict):
    applied: list[StateData]
    a_then_b: list[TransformationData]
    b_then_a: list[TransformationData]
    inverse: list[TransformationData]
    order: str
    powers: list[PowerData]
    composed_state: list[StateData]


class ValidCase(TypedDict):
    id: str
    domain: DomainData
    a: list[TransformationData]
    b: list[TransformationData]
    state: list[StateData]
    expected: ExpectedData


class LargeCase(TypedDict):
    id: str
    domain: DomainData
    a: list[TransformationData]
    order: str
    powers: list[PowerData]


class ValidDocument(TypedDict):
    format: str
    records: list[ValidCase]
    large_integer: LargeCase


class InvalidBase(TypedDict):
    id: str
    error: Literal["TypeError", "ValueError"]


class InvalidDomain(InvalidBase):
    kind: Literal["domain", "compatibility"]
    value: DomainData


class InvalidState(InvalidBase):
    kind: Literal["state"]
    value: list[StateData]


class InvalidTransformation(InvalidBase):
    kind: Literal["transformation"]
    value: list[TransformationData]


class InvalidExponent(InvalidBase):
    kind: Literal["exponent"]
    # Intentionally invalid fixture values are decoded without normalization.
    value: bool | float


type InvalidCase = InvalidDomain | InvalidState | InvalidTransformation | InvalidExponent


class InvalidDocument(TypedDict):
    format: str
    domain: DomainData
    cases: list[InvalidCase]


_FIXTURES = Path(__file__).resolve().parents[3] / "spec" / "fixtures" / "mathematics"


def _valid_document() -> ValidDocument:
    data: ValidDocument = json.loads((_FIXTURES / "valid.json").read_text(encoding="utf-8"))
    assert data["format"] == "twisty-mathematics-fixture-v0"
    return data


def _invalid_document() -> InvalidDocument:
    data: InvalidDocument = json.loads((_FIXTURES / "invalid.json").read_text(encoding="utf-8"))
    assert data["format"] == "twisty-mathematics-invalid-v0"
    return data


def _domain(data: DomainData) -> Domain:
    return Domain(data["coordinate_id"], tuple(Orbit(**orbit) for orbit in data["orbits"]))


def _state(domain: Domain, data: list[StateData]) -> State:
    return State(domain, tuple(OrbitState(tuple(row["pieces"]), tuple(row["orientation"])) for row in data))


def _transformation(domain: Domain, data: list[TransformationData]) -> Transformation:
    return Transformation(
        domain, tuple(OrbitTransformation(tuple(row["permutation"]), tuple(row["orientation_delta"])) for row in data)
    )


@pytest.mark.parametrize("case", _valid_document()["records"], ids=lambda case: case["id"])
def test_valid_fixture(case: ValidCase) -> None:
    domain = _domain(case["domain"])
    a, b = _transformation(domain, case["a"]), _transformation(domain, case["b"])
    state = _state(domain, case["state"])
    expected = case["expected"]
    assert a.apply(state) == _state(domain, expected["applied"])
    assert a.then(b) == _transformation(domain, expected["a_then_b"])
    assert b.then(a) == _transformation(domain, expected["b_then_a"])
    assert a.inverse() == _transformation(domain, expected["inverse"])
    assert a.order() == int(expected["order"])
    assert a.then(b).apply(state) == _state(domain, expected["composed_state"])
    for power in expected["powers"]:
        assert a.pow(int(power["exponent"])) == _transformation(domain, power["transformation"])


def test_large_integer_fixture() -> None:
    case = _valid_document()["large_integer"]
    domain = _domain(case["domain"])
    a = _transformation(domain, case["a"])
    assert a.order() == int(case["order"])
    for power in case["powers"]:
        assert a.pow(int(power["exponent"])) == _transformation(domain, power["transformation"])


@pytest.mark.parametrize("case", _invalid_document()["cases"], ids=lambda case: case["id"])
def test_invalid_fixture(case: InvalidCase) -> None:
    domain = _domain(_invalid_document()["domain"])
    expected_error = TypeError if case["error"] == "TypeError" else ValueError
    with pytest.raises(expected_error):
        match case["kind"]:
            case "domain":
                _domain(case["value"])
            case "compatibility":
                Transformation.identity(domain).then(Transformation.identity(_domain(case["value"])))
            case "state":
                _state(domain, case["value"])
            case "transformation":
                _transformation(domain, case["value"])
            case "exponent":
                # Deliberately exercise the runtime boundary with invalid fixture types.
                methodcaller("pow", case["value"])(Transformation.identity(domain))
