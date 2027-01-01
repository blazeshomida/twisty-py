import tracemalloc
from collections.abc import Iterator
from itertools import islice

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
    ExpansionLimitError,
    Grouping,
    LayerPair,
    LineComment,
    Move,
    Newline,
    Node,
    Pause,
    Slash,
)


def test_structural_vs_action_equality() -> None:
    a = Algorithm.parse("[R, U]")
    b = Algorithm.parse("R U R' U'")
    assert a != b
    assert a.actions_equal(b)
    assert a == Algorithm.parse("[R,U]")
    assert hash(a) == hash(Algorithm.parse("[R,U]"))
    assert Algorithm.parse("r") != Algorithm.parse("Rw")
    assert not Algorithm.parse("r").actions_equal(Algorithm.parse("Rw"))
    assert not Algorithm.parse("R R'").actions_equal(Algorithm())
    assert not Algorithm.parse("R2").actions_equal(Algorithm.parse("R2'"))


def test_operator_structure() -> None:
    a = Algorithm.parse("[R, U]")
    b = Algorithm.parse("F")
    result = (a + b) * -3
    assert tuple(result) == (Grouping(a + b, -3),)
    assert len(result) == 1
    assert str(result) == "([R, U] F)3'"
    assert result.action_count == 15
    assert str(a * 0) == "([R, U])0"
    assert (a * 0).expand() == Algorithm()


def test_large_repetition_laziness() -> None:
    tracemalloc.start()
    try:
        alg = Algorithm.parse("(R U)2147483647")
        assert alg.action_count == 4294967294
        assert tuple(islice(alg.iter_actions(), 4)) == (Move("R"), Move("U"), Move("R"), Move("U"))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    assert peak < 1_000_000
    with pytest.raises(ExpansionLimitError):
        alg.expand()
    with pytest.raises(ExpansionLimitError):
        alg.iter_actions(max_actions=10)
    with pytest.raises(ExpansionLimitError):
        alg.actions_equal(alg)


def test_empty_repetition_and_budget_boundary() -> None:
    empty = Algorithm.parse("((. // note\n)2147483647)2147483647")
    assert empty.action_count == 0
    assert list(empty.iter_actions(max_actions=0)) == []
    assert list(Algorithm.parse("R U").iter_actions(max_actions=2)) == [Move("R"), Move("U")]
    assert Algorithm.parse("R U").expand(max_actions=None) == Algorithm.parse("R U")
    with pytest.raises(ValueError):
        empty.expand(max_actions=-1)


def test_comment_structural_inversion_and_concatenation() -> None:
    a = Algorithm.parse("R // last")
    b = Algorithm.parse("U")
    assert Algorithm.parse(str(a + b)) == a + b
    assert Algorithm.parse(str(a.inverse())) == a.inverse()
    assert a.inverse().inverse() == a
    assert str(a.expand()) == "R"


def _eager_oracle(algorithm: Algorithm) -> tuple[Action, ...]:
    result: list[Action] = []
    for node in algorithm.nodes:
        match node:
            case Grouping(body, amount):
                base = _eager_oracle(body)
            case Commutator(a, b, amount):
                left, right = _eager_oracle(a), _eager_oracle(b)
                base = left + right + _reverse(left) + _reverse(right)
            case Conjugate(a, b, amount):
                left, right = _eager_oracle(a), _eager_oracle(b)
                base = left + right + _reverse(left)
            case Pause() | Newline() | LineComment():
                continue
            case _:
                result.append(node)
                continue
        result.extend((_reverse(base) if amount < 0 else base) * abs(amount))
    return tuple(result)


def _reverse(actions: tuple[Action, ...]) -> tuple[Action, ...]:
    return tuple(action.inverse() for action in reversed(actions))


_LEAVES: st.SearchStrategy[Node] = st.sampled_from(
    [
        Move("R"),
        Move("U", -2),
        Move("r", 0),
        Move("Rw", 3, inner_layer=3, outer_layer=1),
        LayerPair(1, -3),
        LayerPair(0, 0),
        Slash(),
        DialTurn("UR", -3),
        DoubleSignTurn("D", 1),
        Pause(),
        Newline(),
        LineComment(" note [R, U]"),
    ]
)
_AMOUNTS = st.integers(-3, 3)


def _nonempty_alg(children: st.SearchStrategy[Node]) -> st.SearchStrategy[Algorithm]:
    return st.lists(children, min_size=1, max_size=3).map(lambda nodes: Algorithm(tuple(nodes)))


def _containers(children: st.SearchStrategy[Node]) -> st.SearchStrategy[Node]:
    alg = _nonempty_alg(children)
    return st.one_of(
        st.builds(Grouping, alg, _AMOUNTS),
        st.builds(Commutator, alg, alg, _AMOUNTS),
        st.builds(Conjugate, alg, alg, _AMOUNTS),
    )


_ALGORITHMS = st.lists(st.recursive(_LEAVES, _containers, max_leaves=12), max_size=4).map(
    lambda nodes: Algorithm(tuple(nodes))
)


@given(_ALGORITHMS)
@settings(max_examples=400, derandomize=True, deadline=None)
def test_ast_laws(algorithm: Algorithm) -> None:
    expected = _eager_oracle(algorithm)
    assert algorithm.action_count == len(expected)
    assert tuple(algorithm.iter_actions()) == expected
    assert tuple(algorithm.inverse().iter_actions()) == _reverse(expected)
    assert algorithm.inverse().inverse() == algorithm
    assert Algorithm.parse(str(algorithm)) == algorithm
    assert Algorithm.parse(str(algorithm.inverse())) == algorithm.inverse()
    assert algorithm.expand(max_actions=None).nodes == expected
    assert algorithm.actions_equal(algorithm.expand(max_actions=None), max_actions=None)
    assert hash(algorithm) == hash(Algorithm.parse(str(algorithm)))


class _CountingNodes(tuple[Node, ...]):
    """Count visits to the original structural nodes, not elapsed time."""

    visits: int = 0

    def __iter__(self) -> Iterator[Node]:
        for node in super().__iter__():
            self.visits += 1
            yield node

    def __reversed__(self) -> Iterator[Node]:
        for index in range(len(self) - 1, -1, -1):
            self.visits += 1
            yield self[index]


@pytest.mark.parametrize("amount", [1000, -1000])
def test_mixed_repetition_visits_structure_once(amount: int) -> None:
    nodes = _CountingNodes((Pause(), Newline(), LineComment(" note")) * 100 + (Move("R"),))
    body = Algorithm(nodes)
    algorithm = body * amount
    expected = (Move("R", 1 if amount > 0 else -1),) * abs(amount)

    # Structural preparation may inspect the tuple once; iteration must not
    # rescan its annotations on each repetition, in either direction.
    nodes.visits = 0
    assert tuple(algorithm.iter_actions()) == expected
    assert nodes.visits <= len(nodes)

    nodes.visits = 0
    assert algorithm.expand().nodes == expected
    assert nodes.visits <= len(nodes)

    nodes.visits = 0
    assert algorithm.actions_equal(Algorithm(expected))
    assert nodes.visits <= len(nodes)


@pytest.mark.parametrize(
    "source",
    [
        "(. R // note\n U)5",
        "(. R // note\n U)5'",
        "((. R U)3' . F // nested\n)4",
        "([R . // left\n, U . // right\n]2' . F)3",
        "([R . // left\n: U . // right\n]2' . F)3",
        "[. // empty operand\n, R]3",
        "[R: . // empty operand\n]3'",
        "[. // empty\n: (R)0]2147483647",
        "(R0 . U)2",
        "((R)0 . // ignored\n)2147483647",
    ],
)
def test_mixed_structure_preserved(source: str) -> None:
    algorithm = Algorithm.parse(source)
    original = algorithm.nodes
    canonical = str(algorithm)
    original_hash = hash(algorithm)
    # The eager oracle is for small sequences; zero-action huge repetitions
    # are evaluated directly by the lazy iterator.
    expected = _eager_oracle(algorithm) if algorithm.action_count else ()
    assert len(expected) == algorithm.action_count
    assert tuple(algorithm.iter_actions(max_actions=len(expected))) == expected
    assert algorithm.expand(max_actions=len(expected)).nodes == expected
    assert algorithm.actions_equal(Algorithm(expected), max_actions=len(expected))
    assert tuple(algorithm.inverse().iter_actions()) == _reverse(expected)
    assert algorithm.nodes is original
    assert str(algorithm) == canonical
    assert hash(algorithm) == original_hash
    assert Algorithm.parse(canonical) == algorithm
    if expected:
        with pytest.raises(ExpansionLimitError):
            algorithm.iter_actions(max_actions=len(expected) - 1)
        with pytest.raises(ExpansionLimitError):
            algorithm.expand(max_actions=len(expected) - 1)
        with pytest.raises(ExpansionLimitError):
            algorithm.actions_equal(Algorithm(expected), max_actions=len(expected) - 1)


def test_large_mixed_nested_repetition_is_lazy() -> None:
    algorithm = Algorithm.parse("((. R (U)0 // note\n)2147483647 . F)2147483647'")
    assert algorithm.action_count == (2147483647 + 1) * 2147483647
    assert tuple(islice(algorithm.iter_actions(), 4)) == (Move("F", -1),) + (Move("R", -1),) * 3
    with pytest.raises(ExpansionLimitError):
        algorithm.iter_actions(max_actions=100_000)
    with pytest.raises(ExpansionLimitError):
        algorithm.expand()
