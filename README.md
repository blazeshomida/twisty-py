# twisty-py

A typed Python library for modeling and studying twisty puzzles. The first
implemented subsystem is `twisty.notation`: puzzle-independent
parsing, formatting, symbolic inversion and lazy action traversal. The
`twisty.puzzle` namespace remains a foundation placeholder. Public interfaces
are provisional during initial development.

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

## Development

Requires Python 3.14 and uv 0.13.15. There are no runtime dependencies.

```sh
uv sync --locked
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyright
uv run --locked pytest
uv build
uv run --no-project --isolated --with dist/*.whl python -I -c 'import twisty.puzzle; from twisty.notation import Algorithm; assert Algorithm.parse("[R,U]").action_count == 4'
```

The wheel smoke check assumes a fresh build directory containing one wheel.

## License

MIT.
