"""Exact labeled states; no mechanical or observable semantics."""

from dataclasses import dataclass

from ._coordinates import validate_dimensions, validate_orientation, validate_permutation
from ._domain import Domain


@dataclass(frozen=True, slots=True)
class OrbitState:
    pieces: tuple[int, ...]
    orientation: tuple[int, ...]

    def __post_init__(self) -> None:
        validate_permutation(self.pieces, len(self.pieces))
        validate_orientation(self.orientation, len(self.pieces))


@dataclass(frozen=True, slots=True)
class State:
    domain: Domain
    orbits: tuple[OrbitState, ...]

    def __post_init__(self) -> None:
        if type(self.domain) is not Domain:
            raise TypeError("domain must be a Domain")
        if type(self.orbits) is not tuple:
            raise TypeError("orbits must be a tuple")
        if len(self.orbits) != len(self.domain.orbits):
            raise ValueError("orbit count must match domain")
        for definition, orbit in zip(self.domain.orbits, self.orbits, strict=True):
            if type(orbit) is not OrbitState:
                raise TypeError("state orbits must be OrbitState values")
            validate_dimensions(orbit.orientation, definition.num_pieces, definition.num_orientations)

    @classmethod
    def identity(cls, domain: Domain) -> State:
        """Identity coordinates, not necessarily a puzzle's initial state."""
        if type(domain) is not Domain:
            raise TypeError("domain must be a Domain")
        return cls(
            domain,
            tuple(OrbitState(tuple(range(o.num_pieces)), (0,) * o.num_pieces) for o in domain.orbits),
        )

    def __getitem__(self, orbit: str) -> OrbitState:
        return self.orbits[self.domain.index(orbit)]
