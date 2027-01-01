"""Destination-indexed modular transformations with explicit execution order."""

from dataclasses import dataclass
from math import gcd, lcm

from ._coordinates import validate_dimensions, validate_orientation, validate_permutation
from ._domain import Domain
from ._state import OrbitState, State


@dataclass(frozen=True, slots=True)
class OrbitTransformation:
    permutation: tuple[int, ...]
    orientation_delta: tuple[int, ...]

    def __post_init__(self) -> None:
        validate_permutation(self.permutation, len(self.permutation))
        validate_orientation(self.orientation_delta, len(self.permutation))


@dataclass(frozen=True, slots=True)
class Transformation:
    domain: Domain
    orbits: tuple[OrbitTransformation, ...]

    def __post_init__(self) -> None:
        if type(self.domain) is not Domain:
            raise TypeError("domain must be a Domain")
        if type(self.orbits) is not tuple:
            raise TypeError("orbits must be a tuple")
        if len(self.orbits) != len(self.domain.orbits):
            raise ValueError("orbit count must match domain")
        for definition, orbit in zip(self.domain.orbits, self.orbits, strict=True):
            if type(orbit) is not OrbitTransformation:
                raise TypeError("transformation orbits must be OrbitTransformation values")
            validate_dimensions(orbit.orientation_delta, definition.num_pieces, definition.num_orientations)

    @classmethod
    def identity(cls, domain: Domain) -> Transformation:
        if type(domain) is not Domain:
            raise TypeError("domain must be a Domain")
        return cls(
            domain,
            tuple(OrbitTransformation(tuple(range(o.num_pieces)), (0,) * o.num_pieces) for o in domain.orbits),
        )

    def __getitem__(self, orbit: str) -> OrbitTransformation:
        return self.orbits[self.domain.index(orbit)]

    def apply(self, state: State) -> State:
        if type(state) is not State:
            raise TypeError("state must be a State")
        if state.domain != self.domain:
            raise ValueError("incompatible coordinate domains")
        return State(
            self.domain,
            tuple(
                OrbitState(
                    tuple(s.pieces[source] for source in t.permutation),
                    tuple(
                        (s.orientation[source] + delta) % d.num_orientations
                        for source, delta in zip(t.permutation, t.orientation_delta, strict=True)
                    ),
                )
                for d, t, s in zip(self.domain.orbits, self.orbits, state.orbits, strict=True)
            ),
        )

    def then(self, other: Transformation) -> Transformation:
        """Apply self first, other second."""
        if type(other) is not Transformation:
            raise TypeError("other must be a Transformation")
        if other.domain != self.domain:
            raise ValueError("incompatible coordinate domains")
        return Transformation(
            self.domain,
            tuple(
                OrbitTransformation(
                    tuple(a.permutation[source] for source in b.permutation),
                    tuple(
                        (a.orientation_delta[source] + delta) % d.num_orientations
                        for source, delta in zip(b.permutation, b.orientation_delta, strict=True)
                    ),
                )
                for d, a, b in zip(self.domain.orbits, self.orbits, other.orbits, strict=True)
            ),
        )

    def inverse(self) -> Transformation:
        result: list[OrbitTransformation] = []
        for d, t in zip(self.domain.orbits, self.orbits, strict=True):
            inverse_perm = [0] * d.num_pieces
            for destination, source in enumerate(t.permutation):
                inverse_perm[source] = destination
            result.append(
                OrbitTransformation(
                    tuple(inverse_perm),
                    tuple(-t.orientation_delta[source] % d.num_orientations for source in inverse_perm),
                )
            )
        return Transformation(self.domain, tuple(result))

    def pow(self, exponent: int) -> Transformation:
        """Integer powers by binary exponentiation; negative powers use the inverse."""
        if type(exponent) is not int:
            raise TypeError("exponent must be an integer (not bool)")
        base = self.inverse() if exponent < 0 else self
        exponent = abs(exponent)
        result = Transformation.identity(self.domain)
        while exponent:
            if exponent & 1:
                result = result.then(base)
            exponent >>= 1
            if exponent:
                base = base.then(base)
        return result

    def is_identity(self) -> bool:
        return all(
            all(index == source for index, source in enumerate(t.permutation)) and not any(t.orientation_delta)
            for t in self.orbits
        )

    def order(self) -> int:
        """Exact order in the ambient group, not a mechanically legal execution period."""
        result = 1
        for d, t in zip(self.domain.orbits, self.orbits, strict=True):
            seen: set[int] = set()
            for start in range(d.num_pieces):
                if start in seen:
                    continue
                index = start
                length = accumulated = 0
                while index not in seen:
                    seen.add(index)
                    length += 1
                    accumulated += t.orientation_delta[index]
                    index = t.permutation[index]
                contribution = length * (d.num_orientations // gcd(d.num_orientations, accumulated))
                result = lcm(result, contribution)
        return result
