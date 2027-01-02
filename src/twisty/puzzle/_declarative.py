"""Versioned, bounded declarative construction of the existing runtime Definition."""

import json
from collections.abc import Callable
from dataclasses import dataclass, fields
from typing import Literal, TypeIs

from twisty.notation import Algorithm, DialTurn, DoubleSignTurn, Move, Slash

from ._definition import AttachmentGroup, Binding, Definition, Generator, PieceCoordinate, PreserveAttachmentPartition
from ._domain import Domain, Orbit
from ._state import OrbitState, State
from ._transformation import OrbitTransformation, Transformation

_MAX_INTEGER = 2**31 - 1
type JsonValue = int | str | list[JsonValue] | dict[str, JsonValue] | None


class DefinitionDataError(ValueError):
    """Invalid declarative input, with a category and location."""

    def __init__(self, code: str, path: str, detail: str) -> None:
        self.code = code
        self.path = path
        super().__init__(f"{path}: {detail} ({code})")


@dataclass(frozen=True, slots=True)
class DefinitionLimits:
    """Deterministic limits for external input, independent of execution budgets."""

    max_bytes: int = 4_194_304
    max_depth: int = 16
    max_values: int = 1_000_000
    max_text_chars: int = 1_000_000
    max_name_length: int = 256
    max_orbits: int = 64
    max_slots: int = 4096
    max_generators: int = 256
    max_bindings: int = 512
    max_attachments: int = 256
    max_coordinates: int = 500_000

    def __post_init__(self) -> None:
        for descriptor in fields(self):
            value: object = getattr(self, descriptor.name)
            if type(value) is not int or value < 0:
                raise ValueError(f"{descriptor.name} must be a nonnegative integer")
        if self.max_depth > 64:
            raise ValueError("max_depth cannot exceed 64")


def _is_dict(value: object) -> TypeIs[dict[object, object]]:
    return type(value) is dict


def _is_list(value: object) -> TypeIs[list[object]]:
    return type(value) is list


def _limit(actual: int, maximum: int, path: str, label: str) -> None:
    if actual > maximum:
        raise DefinitionDataError("limit", path, f"{label} {actual} exceeds {maximum}")


def _preflight(data: object, limits: DefinitionLimits) -> None:
    """Bound already-decoded trees before constructing domain or coordinate tuples."""
    values = 0
    chars = 0

    def string(value: str, path: str) -> None:
        nonlocal chars
        chars += len(value)
        _limit(chars, limits.max_text_chars, "$", "total string characters")
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise DefinitionDataError("value", path, "strings must contain Unicode scalar values") from exc

    def visit(value: object, depth: int, path: str) -> None:
        nonlocal values
        values += 1
        _limit(values, limits.max_values, "$", "JSON values and keys")
        if _is_dict(value):
            _limit(depth, limits.max_depth, "$", "nesting depth")
            _limit(values + 2 * len(value), limits.max_values, "$", "JSON values and keys")
            for key, child in value.items():
                if type(key) is not str:
                    raise DefinitionDataError("shape", path, "object keys must be strings")
                values += 1
                child_path = f"{path}.{key[:64]}"
                string(key, child_path)
                visit(child, depth + 1, child_path)
        elif _is_list(value):
            _limit(depth, limits.max_depth, "$", "nesting depth")
            _limit(values + len(value), limits.max_values, "$", "JSON values and keys")
            for i, child in enumerate(value):
                visit(child, depth + 1, f"{path}[{i}]")
        elif type(value) is str:
            string(value, path)
        elif type(value) is int:
            if not -_MAX_INTEGER <= value <= _MAX_INTEGER:
                raise DefinitionDataError("limit", path, "integer outside portable integer range")
        elif value is not None:
            raise DefinitionDataError("shape", path, "expected JSON object, array, string, integer or null")

    visit(data, 1, "$")


def _record(value: object, path: str, required: set[str]) -> dict[str, object]:
    if not _is_dict(value):
        raise DefinitionDataError("shape", path, "expected object")
    result: dict[str, object] = {}
    for key, item in value.items():
        if type(key) is not str:
            raise DefinitionDataError("shape", path, "object keys must be strings")
        if key not in required:
            raise DefinitionDataError("field", path, f"unknown field {key!r}")
        result[key] = item
    if missing := required - result.keys():
        raise DefinitionDataError("field", path, f"missing fields: {', '.join(sorted(missing))}")
    return result


def _array(value: object, path: str, maximum: int) -> list[object]:
    if not _is_list(value):
        raise DefinitionDataError("shape", path, "expected array")
    _limit(len(value), maximum, path, "array length")
    return value


def _text(value: object, path: str, limits: DefinitionLimits) -> str:
    if type(value) is not str or not value.strip():
        raise DefinitionDataError("value", path, "expected nonblank string")
    _limit(len(value), limits.max_name_length, path, "name/token length")
    return value


def _integer(value: object, path: str) -> int:
    if type(value) is not int:
        raise DefinitionDataError("value", path, "expected exact integer")
    return value


def _checked[**P, T](path: str, construct: Callable[P, T], *args: P.args, **kwargs: P.kwargs) -> T:
    try:
        return construct(*args, **kwargs)
    except DefinitionDataError:
        raise
    except KeyError as exc:
        raise DefinitionDataError("reference", path, f"unknown reference {exc}") from exc
    except (TypeError, ValueError) as exc:
        raise DefinitionDataError("value", path, str(exc)) from exc


def _vector(value: object, path: str, size: int) -> tuple[int, ...]:
    items = _array(value, path, size)
    if len(items) != size:
        raise DefinitionDataError("value", path, f"expected {size} coordinates")
    return tuple(_integer(item, f"{path}[{i}]") for i, item in enumerate(items))


def _rows[T](
    value: object,
    path: str,
    domain: Domain,
    limits: DefinitionLimits,
    first: str,
    second: str,
    construct: Callable[[tuple[int, ...], tuple[int, ...]], T],
) -> tuple[T, ...]:
    rows = _array(value, path, len(domain.orbits))
    by_name: dict[str, T] = {}
    sizes = {orbit.name: orbit.num_pieces for orbit in domain.orbits}
    for i, row in enumerate(rows):
        row_path = f"{path}[{i}]"
        record = _record(row, row_path, {"orbit", first, second})
        name = _text(record["orbit"], f"{row_path}.orbit", limits)
        if name not in sizes:
            raise DefinitionDataError("reference", row_path, f"unknown orbit {name!r}")
        if name in by_name:
            raise DefinitionDataError("duplicate", row_path, f"duplicate orbit {name!r}")
        a = _vector(record[first], f"{row_path}.{first}", sizes[name])
        b = _vector(record[second], f"{row_path}.{second}", sizes[name])
        by_name[name] = _checked(row_path, construct, a, b)
    if missing := sizes.keys() - by_name.keys():
        raise DefinitionDataError("field", path, f"missing orbit rows: {', '.join(sorted(missing))}")
    return tuple(by_name[orbit.name] for orbit in domain.orbits)


def _coordinates(value: object, path: str, domain: Domain, limits: DefinitionLimits) -> frozenset[PieceCoordinate]:
    items = _array(value, path, sum(orbit.num_pieces for orbit in domain.orbits))
    coordinates: set[PieceCoordinate] = set()
    sizes = {orbit.name: orbit.num_pieces for orbit in domain.orbits}
    for i, item in enumerate(items):
        item_path = f"{path}[{i}]"
        pair = _array(item, item_path, 2)
        if len(pair) != 2:
            raise DefinitionDataError("shape", item_path, "expected [orbit, index]")
        name = _text(pair[0], f"{item_path}[0]", limits)
        index = _integer(pair[1], f"{item_path}[1]")
        if name not in sizes:
            raise DefinitionDataError("reference", item_path, f"unknown orbit {name!r}")
        if not 0 <= index < sizes[name]:
            raise DefinitionDataError("value", item_path, "coordinate index outside orbit")
        coordinate = (name, index)
        if coordinate in coordinates:
            raise DefinitionDataError("duplicate", item_path, "duplicate coordinate")
        coordinates.add(coordinate)
    return frozenset(coordinates)


def definition_from_data(data: object, *, limits: DefinitionLimits = DefinitionLimits()) -> Definition:
    """Construct an immutable Definition from an exact dict/list JSON-compatible tree."""
    if type(limits) is not DefinitionLimits:
        raise TypeError("expected DefinitionLimits")
    _preflight(data, limits)
    root = _record(
        data,
        "$",
        {
            "schema_version",
            "id",
            "coordinate_id",
            "orbits",
            "initial_state",
            "generators",
            "bindings",
            "attachments",
            "layer_pair",
        },
    )
    if _integer(root["schema_version"], "$.schema_version") != 1:
        raise DefinitionDataError("version", "$.schema_version", "unsupported definition schema version")
    puzzle_id = _text(root["id"], "$.id", limits)
    coordinate_id = _text(root["coordinate_id"], "$.coordinate_id", limits)
    orbit_data = _array(root["orbits"], "$.orbits", limits.max_orbits)
    generator_data = _array(root["generators"], "$.generators", limits.max_generators)
    binding_data = _array(root["bindings"], "$.bindings", limits.max_bindings)
    attachment_data = _array(root["attachments"], "$.attachments", limits.max_attachments)
    orbits: list[Orbit] = []
    orbit_names: set[str] = set()
    slots = 0
    for i, row in enumerate(orbit_data):
        path = f"$.orbits[{i}]"
        record = _record(row, path, {"name", "num_pieces", "num_orientations"})
        name = _text(record["name"], f"{path}.name", limits)
        if name in orbit_names:
            raise DefinitionDataError("duplicate", f"{path}.name", f"duplicate orbit {name!r}")
        orbit_names.add(name)
        size = _integer(record["num_pieces"], f"{path}.num_pieces")
        modulus = _integer(record["num_orientations"], f"{path}.num_orientations")
        _limit(size, limits.max_slots, path, "orbit slots")
        orbit = _checked(path, Orbit, name, size, modulus)
        slots += size
        _limit(slots, limits.max_slots, "$.orbits", "total slots")
        orbits.append(orbit)
    domain = _checked("$.orbits", Domain, coordinate_id, tuple(orbits))
    # Bound the full declared dense storage and all sparse coordinate references
    # before constructing State, OrbitTransformation or attachment sets.
    generator_records = [
        _record(item, f"$.generators[{i}]", {"name", "transformation", "policy"})
        for i, item in enumerate(generator_data)
    ]
    coordinate_entries = 2 * slots * (1 + len(generator_records))
    for item in attachment_data:
        if _is_list(item):
            coordinate_entries += 2 * len(item)
    for record in generator_records:
        policy_data = record["policy"]
        if _is_dict(policy_data):
            moving_slots = policy_data.get("moving_slots")
            if _is_list(moving_slots):
                coordinate_entries += 2 * len(moving_slots)
    _limit(coordinate_entries, limits.max_coordinates, "$", "aggregate coordinate entries")
    state_rows = _rows(root["initial_state"], "$.initial_state", domain, limits, "pieces", "orientation", OrbitState)
    initial = _checked("$.initial_state", State, domain, state_rows)
    attachments: list[AttachmentGroup] = []
    for i, item in enumerate(attachment_data):
        path = f"$.attachments[{i}]"
        coords = _coordinates(item, path, domain, limits)
        attachments.append(_checked(path, AttachmentGroup, coords))
    generators: list[Generator] = []
    names: set[str] = set()
    for i, record in enumerate(generator_records):
        path = f"$.generators[{i}]"
        name = _text(record["name"], f"{path}.name", limits)
        if name in names:
            raise DefinitionDataError("duplicate", f"{path}.name", f"duplicate generator {name!r}")
        names.add(name)
        policy: Literal["unconditional"] | PreserveAttachmentPartition
        policy_data = record["policy"]
        if not _is_dict(policy_data):
            raise DefinitionDataError("shape", f"{path}.policy", "expected policy object")
        kind = policy_data.get("kind")
        if kind == "unconditional":
            _record(policy_data, f"{path}.policy", {"kind"})
            policy = "unconditional"
        elif kind == "preserve_attachment_partition":
            guard = _record(policy_data, f"{path}.policy", {"kind", "moving_slots"})
            coords = _coordinates(guard["moving_slots"], f"{path}.policy.moving_slots", domain, limits)
            policy = _checked(f"{path}.policy", PreserveAttachmentPartition, coords)
        else:
            raise DefinitionDataError("value", f"{path}.policy.kind", "unsupported or missing mechanical policy")
        rows = _rows(
            record["transformation"],
            f"{path}.transformation",
            domain,
            limits,
            "permutation",
            "orientation_delta",
            OrbitTransformation,
        )
        transformation = _checked(f"{path}.transformation", Transformation, domain, rows)
        generators.append(_checked(path, Generator, name, transformation, policy))
    bindings: list[Binding] = []
    keys: set[Move | DialTurn | DoubleSignTurn | Slash] = set()
    for i, item in enumerate(binding_data):
        path = f"$.bindings[{i}]"
        record = _record(item, path, {"action", "generator"})
        source = _text(record["action"], f"{path}.action", limits)
        name = _text(record["generator"], f"{path}.generator", limits)
        if name not in names:
            raise DefinitionDataError("reference", f"{path}.generator", f"unknown generator {name!r}")
        algorithm = _checked(f"{path}.action", Algorithm.parse, source)
        if len(algorithm.nodes) != 1:
            raise DefinitionDataError("value", f"{path}.action", "expected one canonical unit action")
        key = algorithm.nodes[0]
        if not isinstance(key, (Move, DialTurn, DoubleSignTurn, Slash)) or str(key) != source:
            raise DefinitionDataError("value", f"{path}.action", "expected one canonical unit action")
        if isinstance(key, (Move, DialTurn)) and key.amount != 1:
            raise DefinitionDataError("value", f"{path}.action", "binding amount must be one")
        if isinstance(key, DoubleSignTurn) and key.direction != 1:
            raise DefinitionDataError("value", f"{path}.action", "binding direction must be positive")
        if key in keys:
            raise DefinitionDataError("duplicate", f"{path}.action", f"duplicate binding {source!r}")
        keys.add(key)
        bindings.append(Binding(key, name))
    pair_data = root["layer_pair"]
    pair = None
    if pair_data is not None:
        items = _array(pair_data, "$.layer_pair", 2)
        if len(items) != 2:
            raise DefinitionDataError("shape", "$.layer_pair", "expected two generator names or null")
        pair = (_text(items[0], "$.layer_pair[0]", limits), _text(items[1], "$.layer_pair[1]", limits))
        if any(name not in names for name in pair):
            raise DefinitionDataError("reference", "$.layer_pair", "unknown layer generator")
    return _checked(
        "$",
        Definition,
        puzzle_id,
        domain,
        initial,
        tuple(generators),
        tuple(bindings),
        tuple(attachments),
        pair,
    )


def _json_depth(source: str, maximum: int) -> None:
    """Bound lexical container nesting before invoking the recursive JSON decoder."""
    depth = 0
    quoted = False
    escaped = False
    for char in source:
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
        elif char in "[{":
            depth += 1
            _limit(depth, maximum, "$", "JSON nesting depth")
        elif char in "]}":
            depth -= 1
    # Syntax, matching brackets and escapes are the stdlib decoder's responsibility.


def _json_integer(token: str) -> int:
    if len(token.removeprefix("-")) > 10:
        raise DefinitionDataError("limit", "$", "integer outside signed 31-bit magnitude")
    value = int(token)
    if not -_MAX_INTEGER <= value <= _MAX_INTEGER:
        raise DefinitionDataError("limit", "$", "integer outside signed 31-bit magnitude")
    return value


def _reject_number(token: str) -> int:
    raise DefinitionDataError("json", "$", f"unsupported numeric token {token[:32]!r}")


def _object_pairs(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise DefinitionDataError("duplicate", "$", f"duplicate JSON object key {key!r}")
        result[key] = value
    return result


def definition_from_json(source: str | bytes, *, limits: DefinitionLimits = DefinitionLimits()) -> Definition:
    """Decode bounded UTF-8 JSON, rejecting duplicate keys and noninteger numbers."""
    if type(limits) is not DefinitionLimits:
        raise TypeError("expected DefinitionLimits")
    if type(source) is str:
        _limit(len(source), limits.max_bytes, "$", "source characters")
        try:
            byte_size = len(source.encode("utf-8"))
        except UnicodeEncodeError as exc:
            raise DefinitionDataError("json", "$", "invalid UTF-8 text") from exc
        _limit(byte_size, limits.max_bytes, "$", "UTF-8 bytes")
        content = source
    elif type(source) is bytes:
        _limit(len(source), limits.max_bytes, "$", "UTF-8 bytes")
        try:
            content = source.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DefinitionDataError("json", "$", "invalid UTF-8 bytes") from exc
    else:
        raise TypeError("expected JSON str or bytes")
    _json_depth(content, limits.max_depth)
    try:
        decoded: object = json.loads(
            content,
            object_pairs_hook=_object_pairs,
            parse_int=_json_integer,
            parse_float=_reject_number,
            parse_constant=_reject_number,
        )
    except json.JSONDecodeError as exc:
        raise DefinitionDataError("json", "$", f"line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    except RecursionError as exc:
        raise DefinitionDataError("limit", "$", "JSON decoder recursion limit") from exc
    return definition_from_data(decoded, limits=limits)


def _encode_coordinates(coordinates: frozenset[PieceCoordinate]) -> list[JsonValue]:
    return [[name, index] for name, index in sorted(coordinates)]


def definition_to_data(definition: Definition) -> dict[str, JsonValue]:
    """Return fresh deterministic JSON-compatible data; no file I/O or canonical byte claim."""
    if type(definition) is not Definition:
        raise TypeError("expected Definition")
    domain = definition.domain
    if any(max(orbit.num_pieces, orbit.num_orientations) > _MAX_INTEGER for orbit in domain.orbits):
        raise DefinitionDataError("limit", "$.orbits", "domain dimensions outside portable integer range")
    identifiers = (
        definition.id,
        domain.coordinate_id,
        *(o.name for o in domain.orbits),
        *(g.name for g in definition.generators),
    )
    for identifier in identifiers:
        try:
            identifier.encode("utf-8")
        except UnicodeEncodeError as exc:
            raise DefinitionDataError("value", "$", "identifiers must contain Unicode scalar values") from exc
    generators: list[JsonValue] = []
    for generator in definition.generators:
        policy: dict[str, JsonValue] = {"kind": "unconditional"}
        if isinstance(generator.policy, PreserveAttachmentPartition):
            policy = {
                "kind": "preserve_attachment_partition",
                "moving_slots": _encode_coordinates(generator.policy.moving_slots),
            }
        rows: list[JsonValue] = [
            {
                "orbit": orbit.name,
                "permutation": list(row.permutation),
                "orientation_delta": list(row.orientation_delta),
            }
            for orbit, row in zip(domain.orbits, generator.transformation.orbits, strict=True)
        ]
        generators.append({"name": generator.name, "transformation": rows, "policy": policy})
    return {
        "schema_version": 1,
        "id": definition.id,
        "coordinate_id": domain.coordinate_id,
        "orbits": [
            {"name": orbit.name, "num_pieces": orbit.num_pieces, "num_orientations": orbit.num_orientations}
            for orbit in domain.orbits
        ],
        "initial_state": [
            {"orbit": orbit.name, "pieces": list(row.pieces), "orientation": list(row.orientation)}
            for orbit, row in zip(domain.orbits, definition.initial_state.orbits, strict=True)
        ],
        "generators": generators,
        "bindings": [{"action": str(binding.key), "generator": binding.generator} for binding in definition.bindings],
        "attachments": [_encode_coordinates(group.pieces) for group in definition.attachments],
        "layer_pair": None if definition.layer_pair is None else list(definition.layer_pair),
    }
