"""Structured notation values and lazy action traversal."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

from ._move import Action, DialTurn, DoubleSignTurn, LayerPair, Move, Slash, validate_integer

MAX_DEPTH = 64
_DEFAULT_EXPANSION_LIMIT = 100_000


class ExpansionLimitError(ValueError):
    """The requested expanded action count exceeds the caller's budget."""


def _validate_budget(value: object) -> None:
    if value is not None and (type(value) is not int or value < 0):
        raise ValueError("max_actions must be a nonnegative integer or None")


def _validate_algorithm(value: object) -> None:
    if not isinstance(value, Algorithm):
        raise TypeError("expected Algorithm")


def _require_tuple(value: object) -> None:
    if not isinstance(value, tuple):
        raise TypeError("nodes must be a tuple")


def _validate_nodes(value: tuple[object, ...]) -> None:
    _require_tuple(value)
    for node in value:
        if not isinstance(
            node,
            (
                Move,
                LayerPair,
                Slash,
                DialTurn,
                DoubleSignTurn,
                Grouping,
                Commutator,
                Conjugate,
                Pause,
                Newline,
                LineComment,
            ),
        ):
            raise TypeError("invalid algorithm node")


@dataclass(frozen=True, slots=True)
class Algorithm:
    """A sequence of immediate nodes, retaining nested symbolic structure."""

    nodes: tuple[Node, ...] = ()
    _action_count: int = field(init=False, repr=False, compare=False)
    _depth: int = field(init=False, repr=False, compare=False)
    _executable_nodes: tuple[Action | Structure, ...] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        _validate_nodes(self.nodes)
        count = 0
        depth = 0
        executable_nodes: list[Action | Structure] = []
        for node in self.nodes:
            match node:
                case Grouping(algorithm, amount):
                    node_count = algorithm.action_count * abs(amount)
                    depth = max(depth, algorithm._depth + 1)
                case Commutator(a, b, amount):
                    node_count = 2 * (a.action_count + b.action_count) * abs(amount)
                    depth = max(depth, a._depth + 1, b._depth + 1)
                case Conjugate(a, b, amount):
                    node_count = (2 * a.action_count + b.action_count) * abs(amount)
                    depth = max(depth, a._depth + 1, b._depth + 1)
                case Pause() | Newline() | LineComment():
                    continue
                case _:
                    node_count = 1
            count += node_count
            if node_count:
                executable_nodes.append(node)
        if depth > MAX_DEPTH:
            raise ValueError(f"algorithm nesting exceeds {MAX_DEPTH}")
        object.__setattr__(self, "_action_count", count)
        object.__setattr__(self, "_depth", depth)
        # Keep the original AST intact; traverse only nodes with executable leaves.
        # Preparing this view once avoids scanning annotations or dead repetitions
        # on every visit to an otherwise executable subtree.
        object.__setattr__(self, "_executable_nodes", tuple(executable_nodes))

    @classmethod
    def parse(cls, source: str) -> Algorithm:
        """Parse notation, raising ParseError with a source location on failure."""
        from ._parser import parse_algorithm

        return parse_algorithm(source)

    @property
    def action_count(self) -> int:
        """Exact expanded action count, including zero-amount action tokens."""
        return self._action_count

    def inverse(self) -> Algorithm:
        """Reverse node order and invert each node, without simplification."""
        return Algorithm(tuple(_inverse_node(node) for node in reversed(self.nodes)))

    def iter_actions(self, *, max_actions: int | None = None) -> Iterator[Action]:
        """Yield executable leaves lazily; raise before traversal if over budget."""
        _validate_budget(max_actions)
        if max_actions is not None and self.action_count > max_actions:
            raise ExpansionLimitError(f"{self.action_count} actions exceed budget {max_actions}")
        return self._walk(backwards=False)

    def _walk(self, *, backwards: bool) -> Iterator[Action]:
        # The prepared view excludes annotations and zero-action structures, but
        # never expands repetitions. Empty operands still traverse as empty sequences.
        nodes = reversed(self._executable_nodes) if backwards else iter(self._executable_nodes)
        for node in nodes:
            match node:
                case Grouping(body, amount):
                    for _ in range(abs(amount)):
                        yield from body._walk(backwards=backwards != (amount < 0))
                case Commutator(a, b, amount):
                    if backwards != (amount < 0):
                        a, b = b, a
                    for _ in range(abs(amount)):
                        yield from a._walk(backwards=False)
                        yield from b._walk(backwards=False)
                        yield from a._walk(backwards=True)
                        yield from b._walk(backwards=True)
                case Conjugate(a, b, amount):
                    for _ in range(abs(amount)):
                        yield from a._walk(backwards=False)
                        yield from b._walk(backwards=backwards != (amount < 0))
                        yield from a._walk(backwards=True)
                case _:
                    yield node.inverse() if backwards else node

    def expand(self, *, max_actions: int | None = _DEFAULT_EXPANSION_LIMIT) -> Algorithm:
        """Materialize executable leaves only. None explicitly removes the cap."""
        return Algorithm(tuple(self.iter_actions(max_actions=max_actions)))

    def actions_equal(self, other: Algorithm, *, max_actions: int | None = _DEFAULT_EXPANSION_LIMIT) -> bool:
        """Compare exact ordered expanded actions; not puzzle equivalence."""
        _validate_algorithm(other)
        _validate_budget(max_actions)
        if self.action_count != other.action_count:
            return False
        return all(
            a == b
            for a, b in zip(
                self.iter_actions(max_actions=max_actions), other.iter_actions(max_actions=max_actions), strict=True
            )
        )

    def __iter__(self) -> Iterator[Node]:
        return iter(self.nodes)

    def __len__(self) -> int:
        return len(self.nodes)

    def __str__(self) -> str:
        from ._formatter import format_algorithm

        return format_algorithm(self)

    def __add__(self, other: Algorithm) -> Algorithm:
        _validate_algorithm(other)
        return Algorithm(self.nodes + other.nodes)

    def __mul__(self, amount: int) -> Algorithm:
        return Algorithm((Grouping(self, amount),))


@dataclass(frozen=True, slots=True)
class Grouping:
    algorithm: Algorithm
    amount: int = 1

    def __post_init__(self) -> None:
        _validate_algorithm(self.algorithm)
        validate_integer(self.amount, "amount")


@dataclass(frozen=True, slots=True)
class Commutator:
    a: Algorithm
    b: Algorithm
    amount: int = 1

    def __post_init__(self) -> None:
        _validate_algorithm(self.a)
        _validate_algorithm(self.b)
        if not self.a.nodes or not self.b.nodes:
            raise ValueError("bracket operands must contain a node")
        validate_integer(self.amount, "amount")


@dataclass(frozen=True, slots=True)
class Conjugate:
    a: Algorithm
    b: Algorithm
    amount: int = 1

    def __post_init__(self) -> None:
        _validate_algorithm(self.a)
        _validate_algorithm(self.b)
        if not self.a.nodes or not self.b.nodes:
            raise ValueError("bracket operands must contain a node")
        validate_integer(self.amount, "amount")


@dataclass(frozen=True, slots=True)
class Pause:
    pass


@dataclass(frozen=True, slots=True)
class Newline:
    pass


@dataclass(frozen=True, slots=True)
class LineComment:
    """Text after //, excluding its (implicitly owned) line terminator."""

    text: str

    def __post_init__(self) -> None:
        _validate_comment(self.text)


def _validate_comment(value: object) -> None:
    if not isinstance(value, str) or "\n" in value or "\r" in value:
        raise ValueError("comment must be text without CR or LF")


Structure = Grouping | Commutator | Conjugate
Annotation = Pause | Newline | LineComment
Node = Action | Structure | Annotation


def _inverse_node(node: Node) -> Node:
    match node:
        case Grouping(algorithm, amount):
            return Grouping(algorithm, -amount)
        case Commutator(a, b, amount):
            return Commutator(b, a, amount)
        case Conjugate(a, b, amount):
            return Conjugate(a, b.inverse(), amount)
        case Pause() | Newline() | LineComment():
            return node
        case _:
            return node.inverse()
