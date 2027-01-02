"""Immutable definitions, named coordinate construction and reusable attachment partitions."""

from dataclasses import dataclass
from typing import Literal

from twisty.notation import DialTurn, DoubleSignTurn, Move, Slash

from ._domain import Domain
from ._state import OrbitState, State
from ._transformation import OrbitTransformation, Transformation

type PieceCoordinate = tuple[str, int]
type BindingKey = Move | DialTurn | DoubleSignTurn | Slash


def _validate_name(value: object, label: str) -> None:
    if type(value) is not str or not value.strip():
        raise ValueError(f"{label} must be nonblank text")


def _validate_key(key: object) -> None:
    if type(key) not in (Move, DialTurn, DoubleSignTurn, Slash):
        raise ValueError("invalid binding key")


def _ordered[T](domain: Domain, records: tuple[tuple[str, T], ...]) -> tuple[T, ...]:
    if type(domain) is not Domain or type(records) is not tuple:
        raise TypeError("expected a Domain and tuple of named rows")
    for record in records:
        if type(record) is not tuple or len(record) != 2 or type(record[0]) is not str:
            raise TypeError("named rows must be (name, value) tuples")
    by_name = dict(records)
    if len(by_name) != len(records):
        raise ValueError("duplicate orbit names")
    if set(by_name) != {orbit.name for orbit in domain.orbits}:
        raise ValueError("missing or unknown orbit names")
    return tuple(by_name[orbit.name] for orbit in domain.orbits)


def state_from_named(domain: Domain, records: tuple[tuple[str, OrbitState], ...]) -> State:
    return State(domain, _ordered(domain, records))


def transformation_from_named(domain: Domain, records: tuple[tuple[str, OrbitTransformation], ...]) -> Transformation:
    return Transformation(domain, _ordered(domain, records))


def _validate_coordinate_structure(coordinates: frozenset[PieceCoordinate]) -> None:
    if type(coordinates) is not frozenset:
        raise TypeError("coordinates must be a frozenset")
    for coordinate in coordinates:
        if type(coordinate) is not tuple or len(coordinate) != 2 or type(coordinate[0]) is not str:
            raise TypeError("coordinates must be (orbit name, index) tuples")
        name, index = coordinate
        if not name.strip() or type(index) is not int or index < 0:
            raise ValueError(f"invalid coordinate: {(name, index)}")


def _validate_coordinate_bounds(domain: Domain, coordinates: frozenset[PieceCoordinate]) -> None:
    for name, index in coordinates:
        if index >= domain.orbits[domain.index(name)].num_pieces:
            raise ValueError(f"invalid coordinate: {(name, index)}")


@dataclass(frozen=True, slots=True)
class AttachmentGroup:
    """Exact labeled piece identities, not slots."""

    pieces: frozenset[PieceCoordinate]

    def __post_init__(self) -> None:
        _validate_coordinate_structure(self.pieces)
        if len(self.pieces) < 2:
            raise ValueError("attachment group requires at least two pieces")


@dataclass(frozen=True, slots=True)
class PreserveAttachmentPartition:
    """A binary moving/stationary partition invariant under the operation."""

    moving_slots: frozenset[PieceCoordinate]

    def __post_init__(self) -> None:
        _validate_coordinate_structure(self.moving_slots)

    def allows(self, state: State, attachments: tuple[AttachmentGroup, ...]) -> bool:
        for group in attachments:
            flags = {(name, state[name].pieces.index(piece)) in self.moving_slots for name, piece in group.pieces}
            if len(flags) > 1:
                return False
        return True


@dataclass(frozen=True, slots=True)
class Generator:
    name: str
    transformation: Transformation
    policy: Literal["unconditional"] | PreserveAttachmentPartition

    def __post_init__(self) -> None:
        if (
            not (type(self.policy) is str and self.policy == "unconditional")
            and type(self.policy) is not PreserveAttachmentPartition
        ):
            raise TypeError("generator needs an explicit mechanical policy")


@dataclass(frozen=True, slots=True)
class Binding:
    key: BindingKey
    generator: str


@dataclass(frozen=True, slots=True)
class Definition:
    id: str
    domain: Domain
    initial_state: State
    generators: tuple[Generator, ...]
    bindings: tuple[Binding, ...]
    attachments: tuple[AttachmentGroup, ...] = ()
    layer_pair: tuple[str, str] | None = None

    def __post_init__(self) -> None:
        _validate_name(self.id, "puzzle definition id")
        if type(self.domain) is not Domain or type(self.initial_state) is not State:
            raise TypeError("invalid definition domain or initial state")
        if self.initial_state.domain != self.domain:
            raise ValueError("initial state domain mismatch")
        if (
            type(self.generators) is not tuple
            or type(self.bindings) is not tuple
            or type(self.attachments) is not tuple
        ):
            raise TypeError("definition collections must be tuples")
        names: dict[str, Generator] = {}
        for attachment in self.attachments:
            if type(attachment) is not AttachmentGroup:
                raise TypeError("invalid attachment group")
            _validate_coordinate_bounds(self.domain, attachment.pieces)
        for generator in self.generators:
            if type(generator) is not Generator:
                raise TypeError("invalid generator")
            _validate_name(generator.name, "generator name")
            if generator.name in names:
                raise ValueError("duplicate generator name")
            names[generator.name] = generator
            if type(generator.transformation) is not Transformation:
                raise TypeError("invalid generator transformation")
            if generator.transformation.domain != self.domain:
                raise ValueError("generator domain mismatch")
            if isinstance(generator.policy, PreserveAttachmentPartition):
                if not self.attachments:
                    raise ValueError("attachment policy requires attachment groups")
                slots = generator.policy.moving_slots
                _validate_coordinate_bounds(self.domain, slots)
                # The partition must cover all changed slots and be invariant as a set.
                for orbit in self.domain.orbits:
                    t = generator.transformation[orbit.name]
                    for destination, source in enumerate(t.permutation):
                        moving = (orbit.name, destination) in slots
                        if moving != ((orbit.name, source) in slots):
                            raise ValueError("guard partition must be invariant under operation")
                        if not moving and (source != destination or t.orientation_delta[destination]):
                            raise ValueError("guard must cover all changed slots")
        if self.attachments and not self.guarded:
            raise ValueError("attachment definitions must declare at least one attachment policy")
        keys: set[BindingKey] = set()
        for binding in self.bindings:
            if type(binding) is not Binding:
                raise TypeError("invalid binding")
            key = binding.key
            _validate_key(key)
            _validate_name(binding.generator, "binding generator")
            if isinstance(key, (Move, DialTurn)) and key.amount != 1:
                raise ValueError("binding amount must be one")
            if isinstance(key, DoubleSignTurn) and key.direction != 1:
                raise ValueError("binding direction must be positive")
            if key in keys or binding.generator not in names:
                raise ValueError("duplicate binding or unresolved generator")
            if isinstance(key, Slash) and names[binding.generator].transformation.order() != 2:
                raise ValueError("slash must be an involution of order two")
            keys.add(key)
        if self.layer_pair is not None:
            if type(self.layer_pair) is not tuple or len(self.layer_pair) != 2:
                raise ValueError("layer pair must name two generators")
            for name in self.layer_pair:
                _validate_name(name, "layer generator name")
            top, bottom = (names.get(name) for name in self.layer_pair)
            if top is None or bottom is None or top.policy != "unconditional" or bottom.policy != "unconditional":
                raise ValueError("layer pair needs two unguarded generators")
            if top.name == bottom.name or top.transformation.then(bottom.transformation) != bottom.transformation.then(
                top.transformation
            ):
                raise ValueError("layer pair generators must be distinct and commute")
            for orbit in self.domain.orbits:
                a, b = top.transformation[orbit.name], bottom.transformation[orbit.name]
                for slot in range(orbit.num_pieces):
                    if (a.permutation[slot] != slot or a.orientation_delta[slot]) and (
                        b.permutation[slot] != slot or b.orientation_delta[slot]
                    ):
                        raise ValueError("layer pair supports must be disjoint")

    @property
    def guarded(self) -> bool:
        return any(generator.policy != "unconditional" for generator in self.generators)
