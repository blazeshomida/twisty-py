"""Conformance of the external declarative boundary and exact runtime round trips."""

import json
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import NotRequired, TypedDict

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from twisty.notation import Move

from . import (
    Binding,
    Definition,
    DefinitionDataError,
    DefinitionLimits,
    Domain,
    Generator,
    IllegalActionError,
    Orbit,
    OrbitState,
    OrbitTransformation,
    Puzzle,
    State,
    Transformation,
    definition_from_data,
    definition_from_json,
    definition_to_data,
)
from ._declarative import JsonValue
from ._test_reference import Reference
from .test_runtime import bandaged, cube, paired

_FIXTURES = Path(__file__).resolve().parents[3] / "spec" / "fixtures" / "declarative"


class _StateRow(TypedDict):
    orbit: str
    pieces: list[int]
    orientation: list[int]


class _Outcome(TypedDict):
    algorithm: str
    state: NotRequired[list[_StateRow]]
    order: NotRequired[int]
    blocked: NotRequired[bool]
    primitive_operations: NotRequired[int]


class _Valid(TypedDict):
    name: str
    definition: dict[str, JsonValue]
    cases: list[_Outcome]


class _Invalid(TypedDict):
    name: str
    definition: object
    code: str
    path: str
    limits: NotRequired[dict[str, int]]


def _valid() -> list[_Valid]:
    return json.loads((_FIXTURES / "valid.json").read_text(encoding="utf-8"))


def _invalid() -> list[_Invalid]:
    return json.loads((_FIXTURES / "invalid.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", _valid(), ids=lambda case: case["name"])
def test_portable_valid(case: _Valid) -> None:
    definition = definition_from_data(case["definition"])
    assert definition_from_json(json.dumps(case["definition"])) == definition
    canonical = definition_to_data(definition)
    assert canonical == case["definition"]
    assert definition_from_json(json.dumps(canonical).encode()) == definition
    assert definition_to_data(definition_from_data(canonical)) == canonical
    puzzle = Puzzle(definition)
    for result in case["cases"]:
        if result.get("blocked"):
            with pytest.raises(IllegalActionError):
                puzzle.execute(puzzle.initial_state, result["algorithm"])
            continue
        assert "state" in result
        expected = {row["orbit"]: row for row in result["state"]}
        execution = puzzle.execute(puzzle.initial_state, result["algorithm"])
        for orbit in puzzle.domain.orbits:
            row = expected[orbit.name]
            assert execution.state[orbit.name] == OrbitState(tuple(row["pieces"]), tuple(row["orientation"]))
        assert execution.transformation.apply(puzzle.initial_state) == execution.state
        if "order" in result:
            assert execution.transformation.order() == result["order"]
        if "primitive_operations" in result:
            assert execution.primitive_operations == result["primitive_operations"]
        assert execution.transformation.inverse().apply(execution.state) == puzzle.initial_state


@pytest.mark.parametrize("case", _invalid(), ids=lambda case: case["name"])
def test_portable_invalid(case: _Invalid) -> None:
    limits = DefinitionLimits(**case.get("limits", {}))
    with pytest.raises(DefinitionDataError) as caught:
        definition_from_data(case["definition"], limits=limits)
    assert caught.value.code == case["code"]
    assert caught.value.path == case["path"]


@pytest.mark.parametrize("builder", [cube, bandaged, paired])
def test_programmatic_equivalence(builder: Callable[[], Puzzle]) -> None:
    # Builders deliberately live in the runtime tests; use their exact runtime values.
    original = builder()
    decoded = definition_from_data(definition_to_data(original.definition))
    assert decoded == original.definition
    assert hash(decoded) == hash(original.definition)
    assert Puzzle(decoded) == original


def _count(value: JsonValue) -> int:
    if isinstance(value, dict):
        return 1 + len(value) + sum(_count(child) for child in value.values())
    if isinstance(value, list):
        return 1 + sum(_count(child) for child in value)
    return 1


def _depth(value: JsonValue) -> int:
    if isinstance(value, dict):
        return 1 + max((_depth(child) for child in value.values()), default=0)
    if isinstance(value, list):
        return 1 + max((_depth(child) for child in value), default=0)
    return 0


def _text_size(value: JsonValue) -> int:
    if isinstance(value, dict):
        return sum(len(key) + _text_size(child) for key, child in value.items())
    if isinstance(value, list):
        return sum(_text_size(child) for child in value)
    return len(value) if isinstance(value, str) else 0


def test_exact_resource_boundaries() -> None:
    definition = cube().definition
    data = definition_to_data(definition)
    source = json.dumps(data, ensure_ascii=False).encode()
    slots = sum(orbit.num_pieces for orbit in definition.domain.orbits)
    limits = DefinitionLimits(
        max_bytes=len(source),
        max_depth=_depth(data),
        max_values=_count(data),
        max_text_chars=_text_size(data),
        max_orbits=len(definition.domain.orbits),
        max_slots=slots,
        max_generators=len(definition.generators),
        max_bindings=len(definition.bindings),
        max_attachments=0,
        max_coordinates=2 * slots * (1 + len(definition.generators)),
    )
    assert definition_from_json(source, limits=limits) == definition
    assert definition_from_data(data, limits=replace(limits, max_bytes=0)) == definition
    for smaller in (
        replace(limits, max_bytes=limits.max_bytes - 1),
        replace(limits, max_depth=limits.max_depth - 1),
        replace(limits, max_values=limits.max_values - 1),
        replace(limits, max_text_chars=limits.max_text_chars - 1),
        replace(limits, max_orbits=0),
        replace(limits, max_slots=slots - 1),
        replace(limits, max_generators=limits.max_generators - 1),
        replace(limits, max_bindings=limits.max_bindings - 1),
        replace(limits, max_coordinates=limits.max_coordinates - 1),
        replace(limits, max_name_length=1),
    ):
        with pytest.raises(DefinitionDataError) as caught:
            definition_from_json(source, limits=smaller)
        assert caught.value.code == "limit"
    with pytest.raises(DefinitionDataError, match="array length"):
        definition_from_data(definition_to_data(bandaged().definition), limits=DefinitionLimits(max_attachments=0))


@pytest.mark.parametrize(
    ("source", "code"),
    [
        ('{"id":"x","id":"y"}', "duplicate"),
        ('{"x":{"a":1,"\\u0061":2}}', "duplicate"),
        ('{"a":NaN}', "json"),
        ('{"a":Infinity}', "json"),
        ('{"a":-Infinity}', "json"),
        ('{"a":1e0}', "json"),
        ('{"a":1.0}', "json"),
        ('{"a":1e9999}', "json"),
        ('{"a":2147483648}', "limit"),
        ('{"a":-2147483648}', "limit"),
        ('{"a":' + "9" * 5000 + "}", "limit"),
        ('{"a":1,}', "json"),
        (b"\xff", "json"),
        (b"\xef\xbb\xbf{}", "json"),
        ('{"a":"\\ud800"}', "value"),
        ("[" * 100 + "0" + "]" * 100, "limit"),
    ],
)
def test_json_rejections(source: str | bytes, code: str) -> None:
    with pytest.raises(DefinitionDataError) as caught:
        definition_from_json(source)
    assert caught.value.code == code


def test_unicode_and_quoted_brackets() -> None:
    definition = replace(cube().definition, id='研究 " [ { \\ ] }')
    data = definition_to_data(definition)
    source = json.dumps(data, ensure_ascii=False)
    assert definition_from_json(source, limits=DefinitionLimits(max_depth=_depth(data))) == definition
    assert len(source.encode()) > len(source)
    with pytest.raises(DefinitionDataError, match="UTF-8 bytes"):
        definition_from_json(source, limits=DefinitionLimits(max_bytes=len(source)))


def test_mutable_input_isolation_and_named_order() -> None:
    data = definition_to_data(paired().definition)
    rows = data["initial_state"]
    assert isinstance(rows, list)
    rows.reverse()
    generators = data["generators"]
    assert isinstance(generators, list)
    first = generators[0]
    assert isinstance(first, dict)
    moves = first["transformation"]
    assert isinstance(moves, list)
    moves.reverse()
    loaded = definition_from_data(data)
    assert loaded == paired().definition
    canonical = definition_to_data(loaded)
    assert canonical == definition_to_data(paired().definition)
    rows.clear()
    moves.clear()
    data.clear()
    assert loaded == paired().definition
    canonical.clear()
    assert definition_to_data(loaded) == definition_to_data(paired().definition)


def test_coordinate_identity_is_separate_from_puzzle_and_schema_identity() -> None:
    definition = cube().definition
    data = definition_to_data(definition)
    data["id"] = "other-puzzle"
    other = definition_from_data(data)
    assert other.domain == definition.domain
    assert other != definition
    data["coordinate_id"] = "other-coordinate-system"
    different = definition_from_data(data)
    assert different.domain != definition.domain
    with pytest.raises(ValueError, match="domain"):
        Puzzle(different).apply(definition.initial_state, "R")


def test_decoded_container_and_cycle_rejection() -> None:
    cycle: list[object] = []
    cycle.append(cycle)
    for data in (cycle, {"a": cycle}):
        with pytest.raises(DefinitionDataError, match="depth"):
            definition_from_data(data)
    for malformed in ({"a": (1, 2)}, {1: 2}, {"a": float("nan")}, {"a": object()}):
        with pytest.raises(DefinitionDataError) as caught:
            definition_from_data(malformed)
        assert caught.value.code == "shape"


@settings(max_examples=150, derandomize=True, deadline=None)
@given(st.data())
def test_generated_roundtrip_and_reference(draw: st.DataObject) -> None:
    sizes = draw.draw(st.lists(st.integers(1, 5), min_size=1, max_size=3))
    orbits = tuple(Orbit(f"orbit{i}", n, draw.draw(st.integers(1, 7))) for i, n in enumerate(sizes))
    domain = Domain("generated-coordinates", orbits)

    def coordinates(orbit: Orbit) -> tuple[tuple[int, ...], tuple[int, ...]]:
        permutation = draw.draw(st.permutations(tuple(range(orbit.num_pieces))))
        phases = draw.draw(
            st.lists(st.integers(0, orbit.num_orientations - 1), min_size=orbit.num_pieces, max_size=orbit.num_pieces)
        )
        return tuple(permutation), tuple(phases)

    initial = State(domain, tuple(OrbitState(*coordinates(o)) for o in orbits))
    turns = tuple(Transformation(domain, tuple(OrbitTransformation(*coordinates(o)) for o in orbits)) for _ in range(2))
    definition = Definition(
        "generated",
        domain,
        initial,
        (Generator("a", turns[0], "unconditional"), Generator("b", turns[1], "unconditional")),
        (Binding(Move("R"), "a"), Binding(Move("r"), "a"), Binding(Move("U"), "b")),
    )
    data = definition_to_data(definition)
    assert definition_from_data(data) == definition
    reconstructed = definition_from_json(json.dumps(data))
    assert reconstructed == definition
    assert json.dumps(definition_to_data(reconstructed)) == json.dumps(data)
    puzzle = Puzzle(reconstructed)
    reference = Reference.from_transformation(turns[0])
    assert puzzle.transformation("r") == turns[0]
    assert puzzle.transformation("R").order() == reference.order()
    exponent = draw.draw(st.integers(-20, 20))
    assert puzzle.apply(initial, Move("R", exponent)) == reference.pow(exponent).apply(initial)
    source = "[R,U]3'"
    assert puzzle.transformation(source) == Puzzle(definition).transformation(source)
    assert puzzle.apply(puzzle.apply(initial, source), "[R,U]3") == initial


@settings(max_examples=100, derandomize=True, deadline=None)
@given(st.one_of(st.booleans(), st.floats(), st.none(), st.text(), st.integers(min_value=2**31)))
def test_generated_invalid_integer(value: object) -> None:
    data: dict[str, object] = dict(definition_to_data(cube().definition))
    data["schema_version"] = value
    with pytest.raises(DefinitionDataError):
        definition_from_data(data)


def test_oversized_domain_cannot_encode() -> None:
    domain = Domain("oversized", (Orbit("one", 1, 2**31),))
    definition = Definition("p", domain, State.identity(domain), (), ())
    with pytest.raises(DefinitionDataError, match="portable integer"):
        definition_to_data(definition)


def test_aggregate_sparse_and_dense_limits_before_math_construction() -> None:
    guarded = bandaged().definition
    slots = sum(o.num_pieces for o in guarded.domain.orbits)
    dense = 2 * slots * (1 + len(guarded.generators))
    # Two attached piece identities; partitions of four and two slots.
    entries = dense + 2 * (2 + 4 + 2)
    data = definition_to_data(guarded)
    assert definition_from_data(data, limits=DefinitionLimits(max_coordinates=entries)) == guarded
    data["initial_state"] = None
    with pytest.raises(DefinitionDataError, match="aggregate coordinate entries"):
        definition_from_data(data, limits=DefinitionLimits(max_coordinates=entries - 1))
    # Declared size is bounded even if actual arrays are tiny or absent.
    oversized = definition_to_data(cube().definition)
    rows = oversized["orbits"]
    assert isinstance(rows, list)
    row = rows[0]
    assert isinstance(row, dict)
    row["num_pieces"] = 2**31 - 1
    with pytest.raises(DefinitionDataError, match="orbit slots"):
        definition_from_data(oversized)


def test_invalid_limits_and_exact_input_types() -> None:
    from operator import methodcaller

    for value in (-1, True, 1.5):
        with pytest.raises(ValueError):
            methodcaller("__call__", max_slots=value)(DefinitionLimits)
    with pytest.raises(ValueError, match="64"):
        DefinitionLimits(max_depth=65)

    class DictSubclass(dict[str, object]):
        pass

    with pytest.raises(DefinitionDataError, match="expected JSON"):
        definition_from_data(DictSubclass(definition_to_data(cube().definition)))


class _RawInvalid(TypedDict):
    name: str
    source: str
    code: str
    limits: NotRequired[dict[str, int]]


class _Compatibility(TypedDict):
    name: str
    base: str
    id: str
    coordinate_id: str
    compatible: bool


def _raw_invalid() -> list[_RawInvalid]:
    return json.loads((_FIXTURES / "invalid_json.json").read_text(encoding="utf-8"))


def _compatibility() -> list[_Compatibility]:
    return json.loads((_FIXTURES / "compatibility.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("case", _raw_invalid(), ids=lambda case: case["name"])
def test_portable_raw_json_invalid(case: _RawInvalid) -> None:
    with pytest.raises(DefinitionDataError) as caught:
        definition_from_json(case["source"], limits=DefinitionLimits(**case.get("limits", {})))
    assert caught.value.code == case["code"]


@pytest.mark.parametrize("case", _compatibility(), ids=lambda case: case["name"])
def test_portable_coordinate_compatibility(case: _Compatibility) -> None:
    base = next(c for c in _valid() if c["name"] == case["base"])
    original = definition_from_data(base["definition"])
    changed = definition_to_data(original)
    changed["id"] = case["id"]
    changed["coordinate_id"] = case["coordinate_id"]
    definition = definition_from_data(changed)
    assert definition != original
    assert (definition.domain == original.domain) == case["compatible"]
    if case["compatible"]:
        assert Puzzle(definition).apply(original.initial_state, "R") == Puzzle(original).apply(
            original.initial_state, "R"
        )
    else:
        with pytest.raises(ValueError, match="domain"):
            Puzzle(definition).apply(original.initial_state, "R")
