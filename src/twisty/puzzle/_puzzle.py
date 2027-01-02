"""Resolution and execution; guarded paths never use unchecked static composition."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from twisty.notation import (
    Action,
    Algorithm,
    Commutator,
    Conjugate,
    DialTurn,
    DoubleSignTurn,
    Grouping,
    LayerPair,
    LineComment,
    Move,
    Newline,
    Pause,
    Slash,
)

from ._definition import BindingKey, Definition, Generator, PreserveAttachmentPartition
from ._domain import Domain
from ._state import State
from ._transformation import Transformation


class UnsupportedActionError(ValueError):
    """Well-formed notation without a binding in this definition."""


class GuardedTransformationError(ValueError):
    """A guarded algorithm needs an initial state and checked execution."""


class ExecutionLimitError(ValueError):
    """An execution budget was exceeded."""


class IllegalActionError(ValueError):
    def __init__(self, action: Action, action_index: int, operation_index: int) -> None:
        self.action = action
        self.action_index = action_index
        self.operation_index = operation_index
        super().__init__(f"blocked {action} at action {action_index}, operation {operation_index}")


@dataclass(frozen=True, slots=True)
class ExecutionBudget:
    """Deterministic per-call limits; see spec/runtime.md for accounting units."""

    max_actions: int = 100_000
    max_operations: int = 100_000
    max_nodes: int = 100_000
    max_source_length: int = 1_000_000
    max_visits: int = 10_000_000
    max_math_work: int = 100_000_000
    max_integer_bits: int = 4096

    def __post_init__(self) -> None:
        for limit in (
            self.max_actions,
            self.max_operations,
            self.max_nodes,
            self.max_source_length,
            self.max_visits,
            self.max_math_work,
            self.max_integer_bits,
        ):
            if type(limit) is not int or limit < 0:
                raise ValueError("budget limits must be nonnegative integers")


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    """Successful execution only; guarded transforms are legal from the given input only."""

    state: State
    transformation: Transformation
    symbolic_actions: int
    primitive_operations: int | None


@dataclass(frozen=True, slots=True)
class _Resolved:
    generator: Generator
    amount: int


@dataclass(frozen=True, slots=True)
class _Paired:
    transformation: Transformation


type Input = str | Action | Algorithm


@dataclass(slots=True)
class _Work:
    """Conservative, deterministic accounting for kernel calls (not elapsed time)."""

    remaining: int
    weight: int

    def charge(self, calls: int = 1) -> None:
        cost = calls * self.weight
        if cost > self.remaining:
            raise ExecutionLimitError("mathematical work budget exceeded")
        self.remaining -= cost

    def identity(self, domain: Domain) -> Transformation:
        self.charge()
        return Transformation.identity(domain)

    def then(self, a: Transformation, b: Transformation) -> Transformation:
        self.charge()
        return a.then(b)

    def inverse(self, transformation: Transformation) -> Transformation:
        self.charge()
        return transformation.inverse()

    def power(self, transformation: Transformation, amount: int) -> Transformation:
        if amount == 1:
            return transformation
        if amount == -1:
            return self.inverse(transformation)
        n = abs(amount)
        # Kernel pow: identity, optional inverse, popcount compositions and squarings.
        self.charge(1 + int(amount < 0) + n.bit_count() + max(0, n.bit_length() - 1))
        return transformation.pow(amount)

    def apply(self, transformation: Transformation, state: State) -> State:
        self.charge()
        return transformation.apply(state)


def _inspect_structure(algorithm: Algorithm, budget: ExecutionBudget, *, guarded: bool) -> None:
    """Count all original node occurrences; count scheduled prepared traversal visits.

    A visit is one sequence entry (including empty bracket operands) or one
    executable node occurrence. No repeated subtree is expanded here.
    """
    nodes = 0

    def check_amount(amount: int) -> None:
        if amount.bit_length() > budget.max_integer_bits:
            raise ExecutionLimitError("symbolic amount bit limit exceeded")

    def inspect(body: Algorithm) -> int:
        nonlocal nodes
        if type(body) is not Algorithm or type(body.nodes) is not tuple:
            raise TypeError("expected built-in Algorithm with tuple nodes")
        visits = 1
        for node in body.nodes:
            nodes += 1
            if nodes > budget.max_nodes:
                raise ExecutionLimitError("structure node budget exceeded")
            # Notation permits subclasses; execution relies on the exact built-in
            # AST and its cached executable traversal. Reject overrides even in
            # skipped branches before compiling or walking any actions.
            if type(node) not in (
                Grouping,
                Commutator,
                Conjugate,
                Pause,
                Newline,
                LineComment,
                Move,
                DialTurn,
                DoubleSignTurn,
                LayerPair,
                Slash,
            ):
                raise TypeError("expected built-in notation node")
            match node:
                case Grouping(child, amount):
                    check_amount(amount)
                    cost = inspect(child)
                    if amount and child.action_count:
                        visits += 1 + abs(amount) * cost
                case Commutator(a, b, amount):
                    check_amount(amount)
                    first, second = inspect(a), inspect(b)
                    if amount and (a.action_count or b.action_count):
                        visits += 1 + abs(amount) * (2 * first + 2 * second)
                case Conjugate(a, b, amount):
                    check_amount(amount)
                    first, second = inspect(a), inspect(b)
                    if amount and (a.action_count or b.action_count):
                        visits += 1 + abs(amount) * (2 * first + second)
                case Pause() | Newline() | LineComment():
                    continue
                case Move(_, amount) | DialTurn(_, amount) | DoubleSignTurn(_, amount):
                    check_amount(amount)
                    visits += 1
                case LayerPair(top, bottom):
                    check_amount(top)
                    check_amount(bottom)
                    visits += 1
                case Slash():
                    visits += 1
        return visits

    if algorithm.action_count.bit_length() > budget.max_integer_bits:
        raise ExecutionLimitError("expanded action count bit limit exceeded")
    if guarded and algorithm.action_count > budget.max_actions:
        raise ExecutionLimitError("expanded action budget exceeded")
    visits = inspect(algorithm)
    if guarded and visits > budget.max_visits:
        raise ExecutionLimitError("scheduled traversal visit budget exceeded")


@dataclass(frozen=True, slots=True)
class Puzzle:
    definition: Definition
    _bindings: Mapping[BindingKey, Generator] = field(init=False, compare=False, hash=False, repr=False)
    _pair: tuple[Generator, Generator] | None = field(init=False, compare=False, hash=False, repr=False)
    _guarded: bool = field(init=False, compare=False, hash=False, repr=False)
    _weight: int = field(init=False, compare=False, hash=False, repr=False)
    _guard_cost: int = field(init=False, compare=False, hash=False, repr=False)
    _integer_bits: int = field(init=False, compare=False, hash=False, repr=False)

    def __post_init__(self) -> None:
        if type(self.definition) is not Definition:
            raise TypeError("expected Definition")
        names = {g.name: g for g in self.definition.generators}
        # Internal lookup is read-only; definition is the authoritative immutable value.
        object.__setattr__(
            self, "_bindings", MappingProxyType({b.key: names[b.generator] for b in self.definition.bindings})
        )
        pair = self.definition.layer_pair
        object.__setattr__(self, "_pair", None if pair is None else (names[pair[0]], names[pair[1]]))
        object.__setattr__(self, "_guarded", self.definition.guarded)
        weight = sum(1 + orbit.num_pieces for orbit in self.domain.orbits)
        object.__setattr__(self, "_weight", weight)
        # Tuple.index and name lookup each scan at most one domain's weight per member.
        object.__setattr__(self, "_guard_cost", sum(len(group.pieces) for group in self.definition.attachments))
        object.__setattr__(
            self,
            "_integer_bits",
            max(
                max(orbit.num_pieces.bit_length(), orbit.num_orientations.bit_length()) for orbit in self.domain.orbits
            ),
        )

    @property
    def domain(self) -> Domain:
        return self.definition.domain

    @property
    def initial_state(self) -> State:
        return self.definition.initial_state

    def _algorithm(self, action: Input, budget: ExecutionBudget) -> Algorithm:
        if type(action) is str:
            if len(action) > budget.max_source_length:
                raise ExecutionLimitError("source length exceeds budget")
            return Algorithm.parse(action)
        if type(action) is Algorithm:
            return action
        if not (
            type(action) is Move
            or type(action) is DialTurn
            or type(action) is DoubleSignTurn
            or type(action) is Slash
            or type(action) is LayerPair
        ):
            raise TypeError("expected notation source or built-in action or Algorithm")
        return Algorithm((action,))

    def _prepare(self, action: Input, budget: ExecutionBudget) -> tuple[Algorithm, _Work]:
        if type(budget) is not ExecutionBudget:
            raise TypeError("expected ExecutionBudget")
        if self._integer_bits > budget.max_integer_bits:
            raise ExecutionLimitError("domain integer bit limit exceeded")
        algorithm = self._algorithm(action, budget)
        _inspect_structure(algorithm, budget, guarded=self._guarded)
        return algorithm, _Work(budget.max_math_work, self._weight)

    def _resolve(self, action: Action, work: _Work) -> _Resolved | _Paired:
        match action:
            case LayerPair(top, bottom):
                if self._pair is None:
                    raise UnsupportedActionError(str(action))
                a, b = self._pair
                return _Paired(work.then(work.power(a.transformation, top), work.power(b.transformation, bottom)))
            case Move(family, amount):
                key = Move(family, inner_layer=action.inner_layer, outer_layer=action.outer_layer)
            case DialTurn(family, amount):
                key = DialTurn(family, 1)
            case DoubleSignTurn(family, amount):
                key = DoubleSignTurn(family, 1)
            case Slash():
                key, amount = action, 1
        generator = self._bindings.get(key)
        if generator is None:
            raise UnsupportedActionError(str(action))
        return _Resolved(generator, amount)

    def _compile(self, algorithm: Algorithm, work: _Work) -> Transformation:
        identity = work.identity(self.domain)

        def evaluate(body: Algorithm) -> Transformation:
            if not body.action_count:
                return identity
            result: Transformation | None = None
            for node in body.nodes:
                match node:
                    case Grouping(child, amount):
                        if amount == 0 or not child.action_count:
                            continue
                        value = work.power(evaluate(child), amount)
                    case Commutator(a, b, amount):
                        if amount == 0 or not (a.action_count or b.action_count):
                            continue
                        first, second = evaluate(a), evaluate(b)
                        value = work.power(
                            work.then(work.then(work.then(first, second), work.inverse(first)), work.inverse(second)),
                            amount,
                        )
                    case Conjugate(a, b, amount):
                        if amount == 0 or not (a.action_count or b.action_count):
                            continue
                        first, second = evaluate(a), evaluate(b)
                        value = work.power(work.then(work.then(first, second), work.inverse(first)), amount)
                    case Pause() | Newline() | LineComment():
                        continue
                    case _:
                        resolved = self._resolve(node, work)
                        value = (
                            resolved.transformation
                            if isinstance(resolved, _Paired)
                            else work.power(resolved.generator.transformation, resolved.amount)
                        )
                result = value if result is None else work.then(result, value)
            return identity if result is None else result

        return evaluate(algorithm)

    def transformation(self, action: Input, *, budget: ExecutionBudget = ExecutionBudget()) -> Transformation:
        if self._guarded:
            raise GuardedTransformationError("guarded puzzle requires checked execution")
        algorithm, work = self._prepare(action, budget)
        return self._compile(algorithm, work)

    def _check_domain(self, state: State) -> None:
        if type(state) is not State:
            raise TypeError("expected an exact State")
        if state.domain != self.domain:
            raise ValueError("state domain mismatch")

    def _guarded_execute(
        self, state: State, algorithm: Algorithm, budget: ExecutionBudget, work: _Work
    ) -> ExecutionResult:
        # The merged notation implementation already prepares an executable-only view.
        actions = algorithm.iter_actions(max_actions=budget.max_actions)
        accumulated = work.identity(self.domain)
        operations = 0
        for action_index, action in enumerate(actions):
            # Precheck operation count before resolving an atomic pair's powers.
            count = 1 if isinstance(action, (LayerPair, Slash, DoubleSignTurn)) else abs(action.amount)
            if operations + count > budget.max_operations:
                raise ExecutionLimitError("primitive operation budget exceeded")
            resolved = self._resolve(action, work)
            if isinstance(resolved, _Paired):
                state = work.apply(resolved.transformation, state)
                accumulated = work.then(accumulated, resolved.transformation)
                operations += 1
                continue
            generator = resolved.generator
            if not count:
                continue
            step = generator.transformation if resolved.amount >= 0 else work.inverse(generator.transformation)
            for _ in range(count):
                # Construction proves partition invariance for both directions.
                if isinstance(generator.policy, PreserveAttachmentPartition):
                    work.charge(self._guard_cost)
                    if not generator.policy.allows(state, self.definition.attachments):
                        raise IllegalActionError(action, action_index, operations)
                state = work.apply(step, state)
                accumulated = work.then(accumulated, step)
                operations += 1
        return ExecutionResult(state, accumulated, algorithm.action_count, operations)

    def execute(self, state: State, action: Input, *, budget: ExecutionBudget = ExecutionBudget()) -> ExecutionResult:
        """Execute from a structurally valid state, checking declared policies only.

        The caller supplies physically reachable states where required. Failures
        raise without returning a partial result or mutating the original state.
        """
        # A structurally valid compatible State is accepted; no physical reachability claim.
        self._check_domain(state)
        algorithm, work = self._prepare(action, budget)
        if self._guarded:
            return self._guarded_execute(state, algorithm, budget, work)
        t = self._compile(algorithm, work)
        return ExecutionResult(work.apply(t, state), t, algorithm.action_count, None)

    def apply(self, state: State, action: Input, *, budget: ExecutionBudget = ExecutionBudget()) -> State:
        return self.execute(state, action, budget=budget).state

    def is_legal(self, state: State, action: Input, *, budget: ExecutionBudget = ExecutionBudget()) -> bool:
        try:
            self.apply(state, action, budget=budget)
        except IllegalActionError:
            return False
        return True
