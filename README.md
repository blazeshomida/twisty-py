# twisty-py

A typed Python library for modeling and studying twisty puzzles. The initial
foundation establishes the `twisty.puzzle` namespace without implementing a
puzzle or committing to a stable mathematical API.

The project takes a top-down approach: implement useful puzzle operations first,
then extract reusable mathematical primitives as their boundaries become clear.

## Development

Requires Python 3.14 and uv 0.13.15. There are no runtime dependencies.

```sh
uv sync --locked
uv run --locked ruff format --check
uv run --locked ruff check
uv run --locked pyright
uv run --locked pytest
uv build
uv run --no-project --isolated --with dist/*.whl python -I -c 'import twisty.puzzle'
```

The wheel smoke check assumes a fresh build directory containing one wheel.

## License

MIT.
