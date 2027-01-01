from dataclasses import FrozenInstanceError

import pytest

from . import Domain, Orbit


def test_domain_identity_and_ordering() -> None:
    a = Domain("candidate-v1", (Orbit("corners", 8, 3), Orbit("edges", 12, 2)))
    b = Domain("candidate-v1", (Orbit("corners", 8, 3), Orbit("edges", 12, 2)))
    assert a is not b and a == b and hash(a) == hash(b)
    assert a != Domain("candidate-v2", a.orbits)
    assert a != Domain(a.coordinate_id, a.orbits[::-1])
    assert a.index("edges") == 1
    with pytest.raises(KeyError):
        a.index("missing")
    with pytest.raises(FrozenInstanceError):
        attribute = "coordinate_id"
        setattr(a, attribute, "other")


@pytest.mark.parametrize("name", ["", " ", 2, True, None])
def test_invalid_names(name: str) -> None:
    with pytest.raises((TypeError, ValueError)):
        Orbit(name, 1, 1)
    with pytest.raises((TypeError, ValueError)):
        Domain(name, (Orbit("x", 1, 1),))


@pytest.mark.parametrize("value", [0, -1, True, False, 1.0, "1", None])
def test_invalid_dimensions(value: int) -> None:
    with pytest.raises((TypeError, ValueError)):
        Orbit("x", value, 1)
    with pytest.raises((TypeError, ValueError)):
        Orbit("x", 1, value)


@pytest.mark.parametrize("orbits", [(), (Orbit("x", 1, 1), Orbit("x", 2, 1)), [Orbit("x", 1, 1)], (1,)])
def test_invalid_orbit_inventory(orbits: tuple[Orbit, ...]) -> None:
    with pytest.raises((TypeError, ValueError)):
        Domain("x", orbits)


class IntSubclass(int):
    pass


def test_exact_int_policy() -> None:
    with pytest.raises(TypeError):
        Orbit("orbit", IntSubclass(1), 1)
