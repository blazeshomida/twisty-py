"""Programmatic models only: no third-party qualification tables."""

import json
import random
from collections.abc import Iterator
from dataclasses import FrozenInstanceError, replace
from operator import methodcaller
from pathlib import Path
from typing import Literal, TypedDict

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from twisty.notation import (
    Action,
    Algorithm,
    Commutator,
    Conjugate,
    DialTurn,
    DoubleSignTurn,
    Grouping,
    LayerPair,
    Move,
    Node,
    ParseError,
    Pause,
    Slash,
)

from . import (
    AttachmentGroup,
    Binding,
    Definition,
    Domain,
    ExecutionBudget,
    ExecutionLimitError,
    Generator,
    GuardedTransformationError,
    IllegalActionError,
    Orbit,
    OrbitState,
    OrbitTransformation,
    PreserveAttachmentPartition,
    Puzzle,
    State,
    Transformation,
    UnsupportedActionError,
    state_from_named,
    transformation_from_named,
)
from ._test_reference import Reference


def cube() -> Puzzle:
    # Two face turns of a 2x2, independently specified by corner positions:
    # URF UFL ULB UBR DFR DLF DBL DRB. The U/D sticker is orientation zero;
    # cyclic orientation around each corner follows its right-handed frame.
    # U cycles the four upper corners; R cycles URF -> UBR -> DRB -> DFR -> URF.
    domain = Domain("example-corners-v1", (Orbit("corners", 8, 3),))
    u = Transformation(domain, (OrbitTransformation((3, 0, 1, 2, 4, 5, 6, 7), (0,) * 8),))
    r = Transformation(domain, (OrbitTransformation((4, 1, 2, 0, 7, 5, 6, 3), (2, 0, 0, 1, 1, 0, 0, 2)),))
    return Puzzle(
        Definition(
            "two-face-cube",
            domain,
            State.identity(domain),
            (Generator("right", r, "unconditional"), Generator("up", u, "unconditional")),
            (Binding(Move("R"), "right"), Binding(Move("U"), "up"), Binding(Move("r"), "right")),
        )
    )


def bandaged() -> Puzzle:
    # Synthetic sliding groups. R cycles all four slots and transports the
    # attached identities 0 and 1 into U's partition. U is blocked initially
    # but legal after R. Partition membership is checked by identity.
    domain = Domain("example-bandage", (Orbit("pieces", 4, 2),))
    r = Transformation(domain, (OrbitTransformation((3, 0, 1, 2), (1, 1, 0, 0)),))
    u = Transformation(domain, (OrbitTransformation((0, 2, 1, 3), (0,) * 4),))
    return Puzzle(
        Definition(
            "bandage",
            domain,
            State.identity(domain),
            (
                Generator("R", r, PreserveAttachmentPartition(frozenset(("pieces", i) for i in range(4)))),
                Generator("U", u, PreserveAttachmentPartition(frozenset({("pieces", 1), ("pieces", 2)}))),
            ),
            (Binding(Move("R"), "R"), Binding(Move("U"), "U")),
            (AttachmentGroup(frozenset({("pieces", 0), ("pieces", 1)})),),
        )
    )


def paired() -> Puzzle:
    domain = Domain("example-pair", (Orbit("top", 1, 12), Orbit("bottom", 1, 12)))
    top = Transformation(domain, (OrbitTransformation((0,), (1,)), OrbitTransformation((0,), (0,))))
    bottom = Transformation(domain, (OrbitTransformation((0,), (0,)), OrbitTransformation((0,), (1,))))
    return Puzzle(
        Definition(
            "paired",
            domain,
            State.identity(domain),
            (Generator("top", top, "unconditional"), Generator("bottom", bottom, "unconditional")),
            (Binding(DialTurn("T", 1), "top"), Binding(DoubleSignTurn("B", 1), "bottom")),
            layer_pair=("top", "bottom"),
        )
    )


def test_static_example_and_nonidentity_initial() -> None:
    p = cube()
    assert p.transformation("R").order() == p.transformation("U").order() == 4
    assert p.transformation("R U") != p.transformation("U R")
    assert p.transformation("r") == p.transformation("R")
    state = p.apply(p.initial_state, "R U")
    q = Puzzle(replace(p.definition, id="other", initial_state=state))
    assert q.initial_state != State.identity(q.domain)
    assert q.apply(q.initial_state, "U' R'") == p.initial_state
    result = q.execute(state, "[R,U]")
    assert result.state == result.transformation.apply(state)
    assert result.symbolic_actions == 4 and result.primitive_operations is None
    assert hash(q.definition) == hash(q.definition)
    for value, name in ((q.definition, "id"), (q.definition.generators[0], "policy"), (q, "definition")):
        with pytest.raises(FrozenInstanceError):
            setattr(value, name, None)


@pytest.mark.parametrize("source", ["", ".", "(Unknown)0", "([R, Unknown])0", "R0", "(R)0", "[R,U]0", "(. )999999"])
def test_empty_identity(source: str) -> None:
    for p in (cube(), bandaged()):
        assert p.apply(p.initial_state, source) == p.initial_state


@pytest.mark.parametrize("source", ["Unknown0", "Unknown", "[R,Unknown]", "3Rw", "UR3+", "/", "(1, 2)", "R++"])
def test_unsupported(source: str) -> None:
    for p in (cube(), bandaged()):
        with pytest.raises(UnsupportedActionError):
            p.is_legal(p.initial_state, source)


def test_domain_and_syntax_errors() -> None:
    p = cube()
    with pytest.raises(ParseError):
        p.is_legal(p.initial_state, "[R,")
    with pytest.raises(ValueError, match="domain"):
        p.apply(State.identity(Domain("different", p.domain.orbits)), "")
    with pytest.raises(TypeError):
        methodcaller("apply", p.initial_state, 3)(p)
    with pytest.raises(TypeError):
        methodcaller("apply", None, "R")(p)
    with pytest.raises(TypeError):
        methodcaller("apply", p.initial_state, "R", budget=None)(p)


def test_named_boundary() -> None:
    d = Domain("example", (Orbit("a", 2, 3), Orbit("b", 2, 3)))
    a, b = OrbitState((1, 0), (2, 0)), OrbitState((0, 1), (0, 1))
    assert state_from_named(d, (("b", b), ("a", a))) == State(d, (a, b))
    t1, t2 = OrbitTransformation((1, 0), (0, 2)), OrbitTransformation((0, 1), (1, 0))
    assert transformation_from_named(d, (("b", t2), ("a", t1))) == Transformation(d, (t1, t2))
    for rows in [(("a", a), ("a", b)), (("a", a),), (("a", a), ("c", b))]:
        with pytest.raises(ValueError):
            state_from_named(d, rows)


def test_missing_policy_and_inconsistent_definitions() -> None:
    d = bandaged().definition
    g = d.generators[1]
    with pytest.raises(TypeError):
        methodcaller("__call__", g.name, g.transformation)(Generator)
    with pytest.raises(TypeError, match="explicit"):
        methodcaller("__call__", g.name, g.transformation, None)(Generator)
    with pytest.raises(ValueError, match="attachment definitions"):
        replace(d, generators=tuple(replace(x, policy="unconditional") for x in d.generators))
    with pytest.raises(ValueError, match="requires attachment"):
        replace(d, attachments=())
    with pytest.raises(ValueError, match="cover"):
        replace(d, generators=(d.generators[0], replace(g, policy=PreserveAttachmentPartition(frozenset()))))
    with pytest.raises(ValueError, match="invariant"):
        replace(
            d, generators=(d.generators[0], replace(g, policy=PreserveAttachmentPartition(frozenset({("pieces", 1)}))))
        )
    with pytest.raises(ValueError):
        replace(d, bindings=d.bindings + d.bindings)
    with pytest.raises(ValueError):
        replace(d, generators=d.generators + d.generators)
    with pytest.raises(ValueError):
        replace(d, bindings=(Binding(Move("R", 2), "R"),))
    with pytest.raises(ValueError):
        replace(d, bindings=(Binding(Move("R"), "unknown"),))
    with pytest.raises(ValueError):
        replace(d, initial_state=cube().initial_state)
    with pytest.raises(ValueError):
        replace(d, layer_pair=("R", "U"))


def test_state_ingestion_is_not_reachability() -> None:
    p = cube()
    twisted = State(p.domain, (OrbitState(tuple(range(8)), (1, 0, 0, 0, 0, 0, 0, 0)),))
    # The physical 2x2 corner-twist sum is nonzero. Ambient ingestion is explicit.
    assert p.apply(twisted, "") == twisted
    assert p.apply(p.apply(twisted, "R"), "R'") == twisted
    assert Puzzle(replace(p.definition, initial_state=twisted)).initial_state == twisted
    q = bandaged()
    inconsistent = State(q.domain, (OrbitState((0, 2, 1, 3), (0,) * 4),))
    assert q.apply(inconsistent, "") == inconsistent
    assert q.is_legal(inconsistent, "R")  # declared partition does not certify geometry
    assert q.is_legal(inconsistent, "R0")
    assert not q.is_legal(q.initial_state, "U")
    assert not q.is_legal(inconsistent, "U")  # split identities in that partition


@pytest.mark.parametrize("source", ["U U'", "U2", "(U)2", "[U,R]", "[U:R]", "U4", "U'"])
def test_illegal_intermediate_never_cancelled(source: str) -> None:
    p = bandaged()
    state = p.initial_state
    with pytest.raises(IllegalActionError) as caught:
        p.apply(state, source)
    assert caught.value.action_index == caught.value.operation_index == 0
    assert state == p.initial_state
    assert not p.is_legal(state, source)
    with pytest.raises(GuardedTransformationError):
        p.transformation(source)


def test_failure_after_prefix_and_inverse() -> None:
    p = bandaged()
    before = p.initial_state
    with pytest.raises(IllegalActionError) as caught:
        p.execute(before, "R2 . U R")
    assert caught.value.action == Move("U")
    assert caught.value.action_index == 1 and caught.value.operation_index == 2
    assert before == State.identity(p.domain)
    result = p.execute(before, "(R')3")
    assert result.symbolic_actions == result.primitive_operations == 3
    assert result.transformation.apply(before) == result.state
    assert p.apply(result.state, "R3") == before
    assert p.is_legal(p.apply(before, "R"), "U")
    after = p.apply(before, "R U")
    assert p.apply(after, "U' R'") == before
    # Last action is never visited after a mechanical failure.
    with pytest.raises(IllegalActionError):
        p.execute(before, "U Unknown")


def test_atomic_pair_signed_actions() -> None:
    p = paired()
    state = p.apply(p.initial_state, "(1,-3) T2+ B--")
    assert state["top"].orientation == (3,)
    assert state["bottom"].orientation == (8,)
    assert p.apply(state, Algorithm.parse("(1,-3) T2+ B--").inverse()) == p.initial_state
    assert p.transformation(LayerPair(120000, 120001)) == p.transformation("(0,1)")
    with pytest.raises(ValueError, match="involution"):
        replace(p.definition, bindings=(Binding(Slash(), "top"),))
    with pytest.raises(ValueError):
        replace(p.definition, layer_pair=("top", "top"))


def test_guarded_pair_and_slash_atom() -> None:
    domain = Domain("two-layers", (Orbit("top", 2, 1), Orbit("bottom", 2, 1)))
    identity = State.identity(domain)
    stay, swap = OrbitTransformation((0, 1), (0, 0)), OrbitTransformation((1, 0), (0, 0))
    a, b = Transformation(domain, (swap, stay)), Transformation(domain, (stay, swap))
    p = Puzzle(
        Definition(
            "pair",
            domain,
            identity,
            (
                Generator("top", a, "unconditional"),
                Generator("bottom", b, "unconditional"),
                Generator(
                    "slice",
                    a.then(b),
                    PreserveAttachmentPartition(frozenset((o.name, i) for o in domain.orbits for i in range(2))),
                ),
            ),
            (Binding(Slash(), "slice"),),
            (AttachmentGroup(frozenset({("top", 0), ("bottom", 0)})),),
            ("top", "bottom"),
        )
    )
    result = p.execute(identity, "(1,1)/")
    assert result.state == identity and result.primitive_operations == 2
    assert p.execute(identity, "(0,0)", budget=ExecutionBudget(max_operations=1)).primitive_operations == 1
    with pytest.raises(ExecutionLimitError):
        p.execute(identity, "(1000,1000)", budget=ExecutionBudget(max_operations=0, max_math_work=0))


def test_structural_budgets_include_skipped_subtrees() -> None:
    for p in (cube(), bandaged()):
        for source in (". . . .", "(. . .)0", "(Unknown Unknown Unknown)0"):
            with pytest.raises(ExecutionLimitError, match="structure"):
                p.apply(p.initial_state, source, budget=ExecutionBudget(max_nodes=2))
        with pytest.raises(ExecutionLimitError, match="source"):
            p.apply(p.initial_state, "R U", budget=ExecutionBudget(max_source_length=1))
        with pytest.raises(ExecutionLimitError, match="symbolic amount"):
            p.apply(p.initial_state, "R1000000", budget=ExecutionBudget(max_integer_bits=10))


def test_guarded_visits_and_operations_budget() -> None:
    p = bandaged()
    state = p.initial_state
    assert p.execute(state, "(R)2", budget=ExecutionBudget(max_visits=6)).primitive_operations == 2
    with pytest.raises(ExecutionLimitError, match="visit"):
        p.apply(state, "(R)2", budget=ExecutionBudget(max_visits=5))
    with pytest.raises(ExecutionLimitError, match="expanded"):
        p.apply(state, "(R)10000", budget=ExecutionBudget(max_actions=10))
    with pytest.raises(ExecutionLimitError, match="primitive"):
        p.apply(state, "R1000000000", budget=ExecutionBudget(max_operations=10))
    assert p.execute(state, "R0", budget=ExecutionBudget(max_operations=0)).primitive_operations == 0
    assert p.apply(state, "[.,R]") == state
    assert p.apply(state, "[.:R]") == p.apply(state, "R")
    assert p.apply(state, "(. R .)4") == state


def test_static_compressed_and_mathematical_budget() -> None:
    p = cube()
    t = p.transformation("R U")
    assert p.transformation("(R U)1000000000", budget=ExecutionBudget(max_actions=0, max_operations=0)) == t.pow(
        1000000000
    )
    with pytest.raises(ExecutionLimitError, match="mathematical"):
        p.transformation("(R U)1000000000", budget=ExecutionBudget(max_math_work=50))
    # Domain weight 9; identity plus final application on a unit move.
    assert p.apply(p.initial_state, "R", budget=ExecutionBudget(max_math_work=18)) != p.initial_state
    with pytest.raises(ExecutionLimitError, match="mathematical"):
        p.apply(p.initial_state, "R", budget=ExecutionBudget(max_math_work=17))
    body = Algorithm.parse("R")
    for _ in range(32):
        body = Algorithm((Grouping(body, 2),))
    assert p.transformation(body).is_identity()
    with pytest.raises(ExecutionLimitError, match="count bit"):
        p.transformation(body, budget=ExecutionBudget(max_integer_bits=32))
    # Reused empty trees count as occurrences; no exponential traversal before rejecting.
    body = Algorithm.parse(".")
    for _ in range(32):
        body = Algorithm((Grouping(body), Grouping(body)))
    with pytest.raises(ExecutionLimitError, match="structure"):
        p.transformation(body, budget=ExecutionBudget(max_nodes=30))


class _HiddenAlgorithm(Algorithm):
    def __iter__(self) -> Iterator[Node]:
        return iter(())


class _ExtraActions(Algorithm):
    def _walk(self, *, backwards: bool) -> Iterator[Action]:
        return iter((Move("R", -1 if backwards else 1),) * 3)


class _DerivedMove(Move):
    pass


class _DerivedGrouping(Grouping):
    pass


class _NodeTuple(tuple[Node, ...]):
    pass


@pytest.mark.parametrize(
    "algorithm",
    [
        Algorithm((Grouping(_HiddenAlgorithm((Move("R"),) * 3)),)),
        Algorithm((Grouping(_ExtraActions((Move("R"),))),)),
        Algorithm((Grouping(_HiddenAlgorithm((Move("R"),)), 0),)),
        Algorithm((Commutator(Algorithm((Move("R"),)), _HiddenAlgorithm((Pause(),))),)),
        Algorithm((Conjugate(_ExtraActions((Move("R"),)), Algorithm((Move("R"),)), 0),)),
        Algorithm((Grouping(Algorithm((_DerivedMove("R"),))),)),
        Algorithm((_DerivedGrouping(Algorithm((Move("R"),))),)),
        Algorithm((Grouping(Algorithm(_NodeTuple((Move("R"),)))),)),
    ],
)
def test_reject_unsupported_nested_ast(algorithm: Algorithm) -> None:
    for p in (cube(), bandaged()):
        with pytest.raises(TypeError, match="built-in"):
            p.execute(p.initial_state, algorithm)
        with pytest.raises(TypeError, match="built-in"):
            p.is_legal(p.initial_state, algorithm)
    with pytest.raises(TypeError, match="built-in"):
        cube().transformation(algorithm)


def test_reject_ast_subclasses_at_budget_boundary() -> None:
    hidden = _HiddenAlgorithm((Move("R"),) * 3)
    algorithm = Algorithm((Grouping(hidden),))
    assert len(tuple(algorithm.iter_actions())) == algorithm.action_count == 3
    p = bandaged()
    # Old preflight saw only the grouping, then guarded execution visited all three moves.
    for budget in (ExecutionBudget(max_nodes=1), ExecutionBudget(max_visits=3)):
        with pytest.raises(TypeError, match="built-in"):
            p.execute(p.initial_state, algorithm, budget=budget)
    algorithm = Algorithm((Grouping(_ExtraActions((Move("R"),))),))
    assert algorithm.action_count == 1 and len(tuple(algorithm.iter_actions())) == 3
    with pytest.raises(TypeError, match="built-in"):
        p.execute(p.initial_state, algorithm, budget=ExecutionBudget(max_actions=1))


def test_nested_builtin_ast_budget_boundaries() -> None:
    algorithm = Algorithm(
        (
            Grouping(
                Algorithm(
                    (
                        Commutator(
                            Algorithm((Move("R"), Pause())),
                            Algorithm((Move("R", 0),)),
                            -1,
                        ),
                    )
                ),
                2,
            ),
        )
    )
    assert algorithm.action_count == 8
    budget = ExecutionBudget(max_nodes=5, max_visits=22, max_actions=8, max_operations=4)
    for p in (cube(), bandaged()):
        result = p.execute(p.initial_state, algorithm, budget=budget)
        assert result.state == result.transformation.apply(p.initial_state) == p.initial_state
        assert result.symbolic_actions == 8
        with pytest.raises(ExecutionLimitError, match="structure"):
            p.execute(p.initial_state, algorithm, budget=replace(budget, max_nodes=4))
    p = bandaged()
    assert p.execute(p.initial_state, algorithm, budget=budget).primitive_operations == 4
    for boundary, message in (
        (replace(budget, max_visits=21), "visit"),
        (replace(budget, max_actions=7), "expanded"),
        (replace(budget, max_operations=3), "primitive"),
    ):
        with pytest.raises(ExecutionLimitError, match=message):
            p.execute(p.initial_state, algorithm, budget=boundary)


def test_reject_direct_action_subclass() -> None:
    for p in (cube(), bandaged()):
        with pytest.raises(TypeError, match="built-in"):
            p.apply(p.initial_state, _DerivedMove("R"))


@pytest.mark.parametrize(
    ("coordinates", "error"),
    [
        ({("pieces", 0), ("pieces", 1)}, TypeError),
        (frozenset({"pieces"}), TypeError),
        (frozenset({("pieces",)}), TypeError),
        (frozenset({(1, 0)}), TypeError),
        (frozenset({("pieces", True)}), ValueError),
        (frozenset({("pieces", 1.5)}), ValueError),
        (frozenset({("pieces", -1)}), ValueError),
        (frozenset({(" ", 0)}), ValueError),
    ],
)
def test_standalone_attachment_record_validation(coordinates: object, error: type[Exception]) -> None:
    for record_type in (AttachmentGroup, PreserveAttachmentPartition):
        with pytest.raises(error):
            methodcaller("__call__", coordinates)(record_type)


def test_attachment_record_domain_boundary_and_hashability() -> None:
    empty: frozenset[tuple[str, int]] = frozenset()
    for members in (empty, frozenset({("pieces", 0)})):
        with pytest.raises(ValueError, match="at least two"):
            AttachmentGroup(members)
    assert PreserveAttachmentPartition(frozenset()).moving_slots == frozenset()
    group = AttachmentGroup(frozenset({("pieces", 0), ("pieces", 1)}))
    policy = PreserveAttachmentPartition(frozenset({("pieces", 1), ("pieces", 2)}))
    assert group in {group} and policy in {policy}
    for record, field_name in ((group, "pieces"), (policy, "moving_slots")):
        with pytest.raises(FrozenInstanceError):
            setattr(record, field_name, frozenset())
    d = bandaged().definition
    with pytest.raises(ValueError, match="invalid coordinate"):
        replace(d, attachments=(AttachmentGroup(frozenset({("pieces", 0), ("pieces", 4)})),))
    with pytest.raises(KeyError, match="unknown"):
        replace(d, attachments=(AttachmentGroup(frozenset({("pieces", 0), ("unknown", 0)})),))
    g = replace(d.generators[1], policy=PreserveAttachmentPartition(frozenset({("pieces", 4)})))
    with pytest.raises(ValueError, match="invalid coordinate"):
        replace(d, generators=(d.generators[0], g))


def test_large_modulus_budget() -> None:
    domain = Domain("huge-dial", (Orbit("dial", 1, 2**100),))
    t = Transformation.identity(domain)
    p = Puzzle(
        Definition(
            "dial", domain, State.identity(domain), (Generator("R", t, "unconditional"),), (Binding(Move("R"), "R"),)
        )
    )
    with pytest.raises(ExecutionLimitError, match="domain integer"):
        p.apply(p.initial_state, "R", budget=ExecutionBudget(max_integer_bits=100))


static_atoms = st.sampled_from(["R", "U2", "R'", "r", "U'", "R0", "."])
static_expr = st.recursive(
    static_atoms,
    lambda child: st.one_of(
        st.tuples(child, child).map(lambda ab: f"{ab[0]} {ab[1]}"),
        st.tuples(child, st.integers(-3, 3)).map(lambda v: f"({v[0]}){abs(v[1])}{chr(39) if v[1] < 0 else ''}"),
        st.tuples(child, child).map(lambda ab: f"[{ab[0]}, {ab[1]}]"),
        st.tuples(child, child).map(lambda ab: f"[{ab[0]}: {ab[1]}]'"),
    ),
    max_leaves=8,
)


def independent_reference(p: Puzzle, state: State, algorithm: Algorithm) -> State:
    refs = {g.name: Reference.from_transformation(g.transformation) for g in p.definition.generators}
    keys = {b.key: b.generator for b in p.definition.bindings}
    for action in algorithm.iter_actions(max_actions=100000):
        assert isinstance(action, Move)
        state = refs[keys[Move(action.family)]].pow(action.amount).apply(state)
    return state


@settings(max_examples=200, deadline=None, derandomize=True)
@given(static_expr, st.permutations(tuple(range(8))), st.lists(st.integers(0, 2), min_size=8, max_size=8))
def test_structured_against_independent_reference(source: str, pieces: list[int], phases: list[int]) -> None:
    p = cube()
    initial = State(p.domain, (OrbitState(tuple(pieces), tuple(phases)),))
    alg = Algorithm.parse(source)
    actual = p.execute(initial, alg)
    assert actual.state == independent_reference(p, initial, alg)
    assert actual.state == actual.transformation.apply(initial)
    sequential = initial
    for leaf in alg.iter_actions(max_actions=100000):
        sequential = p.apply(sequential, leaf)
    assert sequential == actual.state
    assert p.apply(actual.state, alg.inverse()) == initial


@settings(max_examples=250, deadline=None, derandomize=True)
@given(
    st.permutations(tuple(range(4))),
    st.lists(st.tuples(st.sampled_from(["R", "U"]), st.integers(-3, 3)), min_size=1, max_size=20),
)
def test_guarded_against_independent_reference(pieces: list[int], actions: list[tuple[str, int]]) -> None:
    p = bandaged()
    initial = State(p.domain, (OrbitState(tuple(pieces), (0,) * 4),))
    state = initial
    refs = {g.name: Reference.from_transformation(g.transformation) for g in p.definition.generators}
    operations = 0
    for index, (name, amount) in enumerate(actions):
        # Independent occupied moving set; no runtime guard or resolution used.
        slots = (0, 1, 2, 3) if name == "R" else (1, 2)
        occupants = {state["pieces"].pieces[i] for i in slots}
        if amount and len(occupants & {0, 1}) == 1:
            with pytest.raises(IllegalActionError) as caught:
                p.execute(initial, Algorithm(tuple(Move(n, a) for n, a in actions)))
            assert caught.value.action_index == index and caught.value.operation_index == operations
            return
        state = refs[name].pow(amount).apply(state)
        operations += abs(amount)
    result = p.execute(initial, Algorithm(tuple(Move(n, a) for n, a in actions)))
    assert result.state == state and result.primitive_operations == operations
    assert result.transformation.apply(initial) == state


def test_seeded_orientation_and_algorithm_diversity() -> None:
    p = cube()
    algorithms = random.Random(1618033)
    states = random.Random(2718281)
    sources: set[str] = set()
    results: set[State] = set()
    orientations: set[tuple[int, ...]] = set()
    initial_orientations: set[tuple[int, ...]] = set()
    for i in range(512):
        a, b = (" ".join(algorithms.choices(("R", "U", "R'", "U2"), k=algorithms.randrange(1, 13))) for _ in range(2))
        source = (a, f"({a})3'", f"[{a},{b}]", f"[{a}:{b}]'")[i % 4]
        phases = tuple(states.randrange(3) for _ in range(8))
        initial = State(p.domain, (OrbitState(tuple(states.sample(range(8), 8)), phases),))
        alg = Algorithm.parse(source)
        result = p.apply(initial, alg)
        assert result == independent_reference(p, initial, alg)
        sources.add(source)
        results.add(result)
        initial_orientations.add(phases)
        orientations.add(result["corners"].orientation)
    assert len(sources) > 400 and len(results) > 500
    assert len(initial_orientations) > 450 and len(orientations) > 450
    print("seeded synthetic diversity:", len(sources), len(results), len(initial_orientations), len(orientations))


class Case(TypedDict):
    source: str
    top: int
    bottom: int


def test_portable_runtime_vectors() -> None:
    path = Path(__file__).resolve().parents[3] / "spec" / "fixtures" / "runtime" / "cases.json"
    cases: list[Case] = json.loads(path.read_text(encoding="utf-8"))
    p = paired()
    for case in cases:
        state = p.apply(p.initial_state, case["source"])
        assert state["top"].orientation == (case["top"],)
        assert state["bottom"].orientation == (case["bottom"],)


class AcceptedCase(TypedDict):
    source: str
    outcome: Literal["accepted"]
    pieces: list[int]
    orientation: list[int]
    actions: int
    operations: int


class BlockedCase(TypedDict):
    source: str
    outcome: Literal["blocked"]
    action_index: int
    operation_index: int


def test_portable_guarded_vectors() -> None:
    path = Path(__file__).resolve().parents[3] / "spec" / "fixtures" / "runtime" / "guarded_cases.json"
    cases: list[AcceptedCase | BlockedCase] = json.loads(path.read_text(encoding="utf-8"))
    p = bandaged()
    for case in cases:
        if case["outcome"] == "accepted":
            result = p.execute(p.initial_state, case["source"])
            assert result.state["pieces"] == OrbitState(tuple(case["pieces"]), tuple(case["orientation"]))
            assert result.symbolic_actions == case["actions"] and result.primitive_operations == case["operations"]
            assert result.transformation.apply(p.initial_state) == result.state
        else:
            with pytest.raises(IllegalActionError) as caught:
                p.execute(p.initial_state, case["source"])
            assert caught.value.action_index == case["action_index"]
            assert caught.value.operation_index == case["operation_index"]
