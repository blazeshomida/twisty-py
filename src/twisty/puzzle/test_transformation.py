from dataclasses import FrozenInstanceError
from math import prod

import pytest
from hypothesis import given, seed, settings
from hypothesis import strategies as st
from hypothesis.strategies import DrawFn

from . import Domain, Orbit, OrbitState, OrbitTransformation, State, Transformation
from ._test_reference import Reference, enumerate_group

DOMAIN = Domain("example-v1", (Orbit("a", 3, 3), Orbit("b", 1, 2)))
A = Transformation(DOMAIN, (OrbitTransformation((1, 2, 0), (2, 2, 0)), OrbitTransformation((0,), (1,))))
B = Transformation(DOMAIN, (OrbitTransformation((1, 0, 2), (0, 1, 2)), OrbitTransformation((0,), (0,))))


def test_direction_and_noncommuting() -> None:
    state = State(DOMAIN, (OrbitState((1, 0, 2), (1, 2, 0)), OrbitState((0,), (1,))))
    assert A.then(B) != B.then(A)
    assert A.apply(state)["a"] == OrbitState((0, 2, 1), (1, 2, 1))
    assert A.then(B).apply(state) == B.apply(A.apply(state))
    assert A.apply(state) == Reference.from_transformation(A).apply(state)
    assert A.order() == 18
    assert A.pow(18).is_identity()
    assert A.pow(10**100 + 7) == A.pow((10**100 + 7) % 18)
    assert A.pow(-(10**100) - 7) == A.pow((-(10**100) - 7) % 18)


def test_exact_large_order() -> None:
    moduli = (2**53 + 9, 2**61 - 1)
    domain = Domain("large-integer", tuple(Orbit(str(i), 1, m) for i, m in enumerate(moduli)))
    t = Transformation(domain, tuple(OrbitTransformation((0,), (1,)) for _ in moduli))
    assert t.order() == prod(moduli)
    assert t.pow(t.order()).is_identity()
    assert not t.pow(t.order() - 1).is_identity()


def test_compatibility_and_hashing() -> None:
    equal_domain = Domain(DOMAIN.coordinate_id, DOMAIN.orbits)
    assert A.then(Transformation.identity(equal_domain)) == A
    assert A.apply(State.identity(equal_domain)) == A.apply(State.identity(DOMAIN))
    for domain in (
        Domain("other-v1", DOMAIN.orbits),
        Domain(DOMAIN.coordinate_id, DOMAIN.orbits[::-1]),
        Domain(DOMAIN.coordinate_id, (Orbit("renamed", 3, 3), DOMAIN.orbits[1])),
    ):
        with pytest.raises(ValueError, match="incompatible"):
            A.apply(State.identity(domain))
        with pytest.raises(ValueError, match="incompatible"):
            A.then(Transformation.identity(domain))
    assert len({A, A.inverse().inverse(), B}) == 2
    with pytest.raises(FrozenInstanceError):
        attribute = "permutation"
        setattr(A["a"], attribute, (0, 1, 2))


@pytest.mark.parametrize("exponent", [True, False, 1.0, "1", None, complex(1)])
def test_invalid_exponent(exponent: int) -> None:
    with pytest.raises(TypeError):
        A.pow(exponent)


@pytest.mark.parametrize(
    ("p", "d"),
    [
        ((), ()),
        ((0, 0), (0, 0)),
        ((0, 2), (0, 0)),
        ((-1, 0), (0, 0)),
        ((True, 0), (0, 0)),
        ((0, 1), (0, False)),
        ((0, 1), (0, -1)),
        ((0, 1), (0,)),
        ((0, 1), (0, 1.0)),
        ([0, 1], (0, 0)),
        ((0, 1), [0, 0]),
    ],
)
def test_invalid_orbit_transformation(p: tuple[int, ...], d: tuple[int, ...]) -> None:
    with pytest.raises((TypeError, ValueError)):
        OrbitTransformation(p, d)


@pytest.mark.parametrize(
    "orbits",
    [
        (),
        (OrbitTransformation((0,), (0,)), OrbitTransformation((0,), (0,))),
        (OrbitTransformation((0, 1, 2), (0, 0, 3)), OrbitTransformation((0,), (0,))),
        (OrbitTransformation((0, 1, 2), (0, 0, 0)), OrbitTransformation((0,), (2,))),
        list(A.orbits),
        A.orbits[::-1],
        (1, 2),
    ],
)
def test_invalid_transformation(orbits: tuple[OrbitTransformation, ...]) -> None:
    with pytest.raises((TypeError, ValueError)):
        Transformation(DOMAIN, orbits)


@pytest.mark.parametrize(
    "dims", [((1, 1),), ((1, 5),), ((3, 1),), ((4, 1),), ((2, 3),), ((3, 2),), ((3, 3),), ((2, 2), (1, 3))]
)
def test_exhaustive_small_group(dims: tuple[tuple[int, int], ...]) -> None:
    domain = Domain("exhaustive", tuple(Orbit(str(i), n, m) for i, (n, m) in enumerate(dims)))
    group = enumerate_group(domain)
    refs = tuple(Reference.from_transformation(t) for t in group)
    initial = State(domain, tuple(OrbitState(tuple(reversed(range(n))), (m - 1,) * n) for n, m in dims))
    identity = Transformation.identity(domain)
    for a, ref_a in zip(group, refs, strict=True):
        assert a.inverse() == ref_a.inverse().to_transformation()
        assert a.apply(initial) == ref_a.apply(initial)
        assert ref_a.to_transformation() == a
        assert a.then(a.inverse()) == identity == a.inverse().then(a)
        assert a.order() == ref_a.order()  # first identity by repeated independent composition
        assert a.pow(a.order()).is_identity()
        for exponent in range(-5, 6):
            assert a.pow(exponent) == ref_a.pow(exponent).to_transformation()
        for b, ref_b in zip(group, refs, strict=True):
            assert a.then(b) == ref_a.then(ref_b).to_transformation()


@st.composite
def examples(draw: DrawFn) -> tuple[State, Transformation, Transformation, Transformation]:
    dimensions = draw(st.lists(st.tuples(st.integers(1, 5), st.integers(1, 5)), min_size=1, max_size=3))
    domain = Domain("hypothesis-v1", tuple(Orbit(str(i), n, m) for i, (n, m) in enumerate(dimensions)))

    def coords(n: int, m: int) -> tuple[tuple[int, ...], tuple[int, ...]]:
        p = tuple(draw(st.permutations(tuple(range(n)))))
        o = tuple(draw(st.lists(st.integers(0, m - 1), min_size=n, max_size=n)))
        return p, o

    def transformation() -> Transformation:
        return Transformation(domain, tuple(OrbitTransformation(*coords(n, m)) for n, m in dimensions))

    state = State(domain, tuple(OrbitState(*coords(n, m)) for n, m in dimensions))
    return state, transformation(), transformation(), transformation()


@seed(20261231)
@settings(max_examples=400, deadline=None, database=None)
@given(examples(), st.integers(-30, 30), st.integers(-30, 30))
def test_generated_laws(example: tuple[State, Transformation, Transformation, Transformation], m: int, n: int) -> None:
    s, a, b, c = example
    identity = Transformation.identity(a.domain)
    assert identity.apply(s) == s
    assert a.then(identity) == a == identity.then(a)
    assert a.then(a.inverse()).is_identity() and a.inverse().then(a).is_identity()
    assert a.inverse().inverse() == a
    assert a.then(b).then(c) == a.then(b.then(c))
    assert a.then(b).apply(s) == b.apply(a.apply(s))
    assert a.pow(0).is_identity()
    assert a.pow(-1) == a.inverse()
    assert a.pow(m).then(a.pow(n)) == a.pow(m + n)
    assert a.pow(a.order()).is_identity()
    assert a.order() == Reference.from_transformation(a).order()
    assert a.apply(s) == Reference.from_transformation(a).apply(s)
    assert a.then(b) == Reference.from_transformation(a).then(Reference.from_transformation(b)).to_transformation()
    assert hash(a) == hash(a.inverse().inverse())
    assert s in {s}
    incompatible = Domain("incompatible", a.domain.orbits)
    with pytest.raises(ValueError):
        a.then(Transformation.identity(incompatible))
    with pytest.raises(ValueError):
        a.apply(State.identity(incompatible))


@seed(20261232)
@settings(max_examples=200, deadline=None, database=None)
@given(examples(), st.integers(min_value=0, max_value=100))
def test_generated_invalid_coordinates(
    example: tuple[State, Transformation, Transformation, Transformation], selector: int
) -> None:
    state, a, _, _ = example
    index = selector % len(a.orbits)
    definition = a.domain.orbits[index]
    leaf = a.orbits[index]
    slot = selector % definition.num_pieces
    delta = list(leaf.orientation_delta)
    delta[slot] = definition.num_orientations
    invalid = OrbitTransformation(leaf.permutation, tuple(delta))
    orbits = (*a.orbits[:index], invalid, *a.orbits[index + 1 :])
    with pytest.raises(ValueError):
        Transformation(a.domain, orbits)
    state_leaf = state.orbits[index]
    invalid_state = OrbitState(state_leaf.pieces, tuple(delta))
    with pytest.raises(ValueError):
        State(a.domain, (*state.orbits[:index], invalid_state, *state.orbits[index + 1 :]))
    permutation = list(leaf.permutation)
    permutation[slot] = definition.num_pieces
    with pytest.raises(ValueError):
        OrbitTransformation(tuple(permutation), leaf.orientation_delta)
    with pytest.raises(TypeError):
        OrbitTransformation((True, *leaf.permutation[1:]), leaf.orientation_delta)


@pytest.mark.parametrize("domain", [None, "domain", 1])
def test_wrong_transformation_domain_type(domain: Domain) -> None:
    with pytest.raises(TypeError):
        Transformation(domain, ())
    with pytest.raises(TypeError):
        Transformation.identity(domain)


@pytest.mark.parametrize("state", [None, "state", A])
def test_wrong_apply_operand(state: State) -> None:
    with pytest.raises(TypeError):
        A.apply(state)


@pytest.mark.parametrize("other", [None, "other", State.identity(DOMAIN)])
def test_wrong_then_operand(other: Transformation) -> None:
    with pytest.raises(TypeError):
        A.then(other)


def test_large_cycle_order_without_expansion() -> None:
    # A long cycle with a large modular phase must not allocate n*m points
    # or determine its order by repeated application.
    size = 4096
    modulus = 2**61 - 1
    domain = Domain("large-cycle", (Orbit("cycle", size, modulus),))
    transformation = Transformation(domain, (OrbitTransformation((*range(1, size), 0), (1, *(0,) * (size - 1))),))
    assert transformation.order() == size * modulus
    assert transformation.pow(transformation.order()).is_identity()
    assert not transformation.pow(size).is_identity()
    assert transformation.inverse().apply(transformation.apply(State.identity(domain))) == State.identity(domain)


def test_tuple_subclass_rejected_before_length() -> None:
    class LengthProbe(tuple[int, ...]):
        def __len__(self) -> int:
            raise AssertionError("length must not be inspected before type validation")

    with pytest.raises(TypeError, match="permutation must be a tuple"):
        OrbitTransformation(LengthProbe((0,)), (0,))
