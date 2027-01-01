"""Immutable coordinate domains, not puzzle definitions."""

from dataclasses import dataclass


def _validate_name(name: str, field: str) -> None:
    if type(name) is not str:
        raise TypeError(f"{field} must be a string")
    if not name or not name.strip():
        raise ValueError(f"{field} must not be blank")


def _validate_positive_int(value: int, field: str) -> None:
    if type(value) is not int:
        raise TypeError(f"{field} must be an integer (not bool)")
    if value <= 0:
        raise ValueError(f"{field} must be positive")


@dataclass(frozen=True, slots=True)
class Orbit:
    """Dimensions and name of one ordered piece orbit."""

    name: str
    num_pieces: int
    num_orientations: int

    def __post_init__(self) -> None:
        _validate_name(self.name, "orbit name")
        _validate_positive_int(self.num_pieces, "num_pieces")
        _validate_positive_int(self.num_orientations, "num_orientations")


@dataclass(frozen=True, slots=True)
class Domain:
    """Coordinate convention identity and an ordered, nonempty orbit inventory."""

    coordinate_id: str
    orbits: tuple[Orbit, ...]

    def __post_init__(self) -> None:
        _validate_name(self.coordinate_id, "coordinate_id")
        if type(self.orbits) is not tuple:
            raise TypeError("orbits must be a tuple")
        if not self.orbits:
            raise ValueError("domain must contain at least one orbit")
        if any(type(orbit) is not Orbit for orbit in self.orbits):
            raise TypeError("domain orbits must be Orbit values")
        if len({orbit.name for orbit in self.orbits}) != len(self.orbits):
            raise ValueError("orbit names must be unique")

    def index(self, name: str) -> int:
        if type(name) is not str:
            raise TypeError("orbit name must be a string")
        for index, orbit in enumerate(self.orbits):
            if orbit.name == name:
                return index
        raise KeyError(name)
