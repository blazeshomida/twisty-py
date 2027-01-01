from dataclasses import FrozenInstanceError

import pytest

from . import Domain, Orbit, OrbitState, State

DOMAIN = Domain("state-v1", (Orbit("a", 2, 3), Orbit("b", 1, 2)))


def test_state_identity_and_explicit() -> None:
    identity = State.identity(DOMAIN)
    assert identity["a"] == OrbitState((0, 1), (0, 0))
    assert identity["b"] == OrbitState((0,), (0,))
    explicit = State(DOMAIN, (OrbitState((1, 0), (2, 0)), OrbitState((0,), (1,))))
    assert explicit != identity
    assert len({explicit, identity, State(DOMAIN, explicit.orbits)}) == 2
    with pytest.raises(FrozenInstanceError):
        attribute = "pieces"
        setattr(explicit["a"], attribute, (0, 1))


@pytest.mark.parametrize(
    ("pieces", "orientation"),
    [
        ((), ()),
        ((0, 0), (0, 0)),
        ((0, 2), (0, 0)),
        ((-1, 0), (0, 0)),
        ((False, 1), (0, 0)),
        ((0.0, 1), (0, 0)),
        ((0, 1), (0, True)),
        ((0, 1), (0, -1)),
        ((0, 1), (0,)),
        ((0, 1), (0, 1.0)),
        ([0, 1], (0, 0)),
        ((0, 1), [0, 0]),
        (None, ()),
    ],
)
def test_invalid_leaf(pieces: tuple[int, ...], orientation: tuple[int, ...]) -> None:
    with pytest.raises((TypeError, ValueError)):
        OrbitState(pieces, orientation)


@pytest.mark.parametrize(
    "orbits",
    [
        (),
        (OrbitState((0,), (0,)), OrbitState((0,), (0,))),
        (OrbitState((0, 1), (0, 3)), OrbitState((0,), (0,))),
        (OrbitState((0, 1), (0, 0)), OrbitState((0,), (2,))),
        [OrbitState((0, 1), (0, 0)), OrbitState((0,), (0,))],
        (OrbitState((0,), (0,)), OrbitState((0, 1), (0, 0))),
        (1, 2),
    ],
)
def test_invalid_state(orbits: tuple[OrbitState, ...]) -> None:
    with pytest.raises((TypeError, ValueError)):
        State(DOMAIN, orbits)


@pytest.mark.parametrize("domain", [None, "domain", 1, (Orbit("a", 2, 3),)])
def test_wrong_domain_type(domain: Domain) -> None:
    with pytest.raises(TypeError):
        State(domain, ())
    with pytest.raises(TypeError):
        State.identity(domain)


def test_tuple_subclass_rejected_before_length() -> None:
    class LengthProbe(tuple[int, ...]):
        def __len__(self) -> int:
            raise AssertionError("length must not be inspected before type validation")

    with pytest.raises(TypeError, match="permutation must be a tuple"):
        OrbitState(LengthProbe((0,)), (0,))
