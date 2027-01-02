# twisty-py

A typed Python library for modeling and studying twisty puzzles. Implemented subsystems are
`twisty.notation` (puzzle-independent parsing, formatting, symbolic inversion
and lazy action traversal) and the `twisty.puzzle` mathematical kernel, execution runtime and declarative construction.
Public interfaces are provisional during initial development.

The project takes a top-down approach: implement useful puzzle operations first,
then extract reusable mathematical primitives as their boundaries become clear.

## Notation

```python
from twisty.notation import Algorithm, LayerPair, Slash

algorithm = Algorithm.parse("[R, U]")
assert str(algorithm.expand()) == "R U R' U'"
assert algorithm.actions_equal(Algorithm.parse("R U R' U'"))

paired = Algorithm.parse("(1,-3)/")
assert tuple(paired.iter_actions()) == (LayerPair(1, -3), Slash())
```

Notation preserves symbolic structure and does not determine puzzle-specific
legality or transformation equivalence. Use `iter_actions(max_actions=...)`
for bounded stepwise traversal; eager expansion defaults to a 100,000-action
limit. See the [draft notation specification](spec/notation.md) and
[grammar](spec/notation.ebnf) for the supported dialect and limits.

## Mathematical kernel

```python
from twisty.puzzle import Domain, Orbit, OrbitTransformation, State, Transformation

domain = Domain("example:two-slots-v1", (Orbit("pieces", 2, 3),))
initial = State.identity(domain)
turn = Transformation(domain, (OrbitTransformation((1, 0), (1, 2)),))
state = turn.apply(initial)
assert state["pieces"].pieces == (1, 0)
assert state["pieces"].orientation == (1, 2)
assert turn.order() == 2
assert turn.inverse().apply(state) == initial
assert turn.then(turn).is_identity()
```

The kernel uses destination-indexed coordinates, with `a.then(b)` meaning
apply a first, then b. Domains, exact labeled states and transformations are
immutable, hashable and structurally validated. Identity coordinates need
not be a puzzle's initial state. Structurally valid coordinates do not imply
physical reachability, and an ambient transformation does not imply a
mechanically legal move. The kernel does not depend on notation.

See the draft [domain](spec/domain.md), [state](spec/state.md), and
[transformation](spec/transformation.md) specifications and the
[portable fixtures](spec/fixtures/mathematics/README.md).

## Puzzle execution

Construct a puzzle definition explicitly, with unit-action bindings and an
explicit mechanical policy per generator. Runtime imports are lazy so mathematical
kernel consumers still need not load notation.

```python
from twisty.notation import Algorithm, Move
from twisty.puzzle import (
    Binding,
    Definition,
    Domain,
    Generator,
    Orbit,
    OrbitTransformation,
    Puzzle,
    State,
    Transformation,
)

domain = Domain("example:two-slots-v1", (Orbit("pieces", 2, 3),))
initial = State.identity(domain)
turn = Transformation(domain, (OrbitTransformation((1, 0), (1, 2)),))
puzzle = Puzzle(
    Definition(
        "example",
        domain,
        initial,
        (Generator("turn", turn, "unconditional"),),
        (Binding(Move("R"), "turn"),),
    )
)
algorithm = Algorithm.parse("(R)3")
result = puzzle.execute(initial, algorithm)
assert result.state == turn.apply(initial)
assert result.symbolic_actions == 3
assert puzzle.apply(result.state, algorithm.inverse()) == initial
```

Unconditional definitions compile structured algorithms without expanding
repetitions. Definitions using attachment partition policies execute checked
primitive steps; a blocked step raises IllegalActionError with zero-based
action and operation indices. Both paths preserve input state on failure.
Execution accepts compatible structurally valid states, not certified
physically reachable ones. See the [draft runtime specification](spec/runtime.md)
for policy semantics, supported notation, failure behavior and resource limits.
No catalog or persistent control mechanics is included.

## Declarative puzzle definitions

Use the bounded declarative API to construct the very same immutable runtime
definition from portable data. The draft [format and limits](spec/declarative.md)
describe required fields, notation bindings, explicit policies and failure categories.

```python
import json

from twisty.puzzle import Puzzle, definition_from_json, definition_to_data

source = """{
  "schema_version": 1, "id": "demo", "coordinate_id": "dial-v1",
  "orbits": [{"name": "dial", "num_pieces": 1, "num_orientations": 12}],
  "initial_state": [{"orbit": "dial", "pieces": [0], "orientation": [4]}],
  "generators": [{
    "name": "turn",
    "transformation": [{"orbit": "dial", "permutation": [0], "orientation_delta": [1]}],
    "policy": {"kind": "unconditional"}
  }],
  "bindings": [{"action": "R", "generator": "turn"}],
  "attachments": [], "layer_pair": null
}"""
definition = definition_from_json(source)
puzzle = Puzzle(definition)
assert puzzle.apply(puzzle.initial_state, "R3")["dial"].orientation == (7,)
assert definition_from_json(json.dumps(definition_to_data(definition))) == definition
```

For an already decoded dict/list tree, use `definition_from_data`; raw JSON is
recommended when duplicate-key detection matters. There is no file or catalog
API yet. Coordinate IDs and schema/API remain provisional.

## Development

Requires Python 3.14 and uv 0.13.15. There are no runtime dependencies.

```sh
uv sync --locked
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyright
uv run --locked pytest
uv build
uv run --no-project --isolated --with dist/*.whl python -I -c 'import sys; from twisty.puzzle import Domain, Orbit, State, Transformation; d = Domain("smoke", (Orbit("dial", 1, 12),)); assert "twisty.notation" not in sys.modules; assert Transformation.identity(d).apply(State.identity(d)) == State.identity(d); from twisty.notation import Algorithm; assert Algorithm.parse("[R,U]").action_count == 4; from twisty.notation import Move; from twisty.puzzle import Binding, Definition, Generator, OrbitTransformation, Puzzle; s = State.identity(d); t = Transformation(d, (OrbitTransformation((0,), (1,)),)); p = Puzzle(Definition("smoke", d, s, (Generator("R", t, "unconditional"),), (Binding(Move("R"), "R"),))); assert p.execute(s, Algorithm.parse("(R)13")).state == t.apply(s); import json; from twisty.puzzle import definition_from_json, definition_to_data; assert definition_from_json(json.dumps(definition_to_data(p.definition))) == p.definition'
```

The wheel smoke check assumes a fresh build directory containing one wheel.

## License

MIT.
