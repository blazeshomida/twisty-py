# Agent instructions

## Project and boundaries

- Python 3.14 library; distribution `twisty-py`, import package `twisty`.
- Build useful puzzle operations before extracting shared primitives. Introduce
  modules only when a concrete consumer warrants them.
- Keep public APIs in package `__init__.py` exports; use underscore-prefixed
  implementation modules. Reusable primitives may become public when useful.
- No runtime dependencies without an explicit need and approval.
- Follow relevant skills from [blazeshomida/skills](https://github.com/blazeshomida/skills/tree/8ee7f5a5dc002128ae4e840c2270dc40761e2729)
  at the pinned revision. For code, start with `python`; for setup and tooling,
  use `project-setup`, `dependency-management`, `ci-cd`; for delivery, use
  `git-commit` and `pull-request`. Read applicable references. If unavailable,
  follow local rules and report the gap.

## Commands

| Task | Command |
| --- | --- |
| Install locked environment | `uv sync --locked` |
| Format check | `uv run --locked ruff format --check` |
| Lint | `uv run --locked ruff check` |
| Strict types | `uv run --locked pyright` |
| Tests | `uv run --locked pytest` |
| Build | `uv build` |

For a clean build output, smoke-test the installed wheel:
`uv run --no-project --isolated --with dist/*.whl python -I -c 'import sys; from twisty.puzzle import Domain, Orbit, State, Transformation; d = Domain("smoke", (Orbit("dial", 1, 12),)); assert "twisty.notation" not in sys.modules; assert Transformation.identity(d).apply(State.identity(d)) == State.identity(d); from twisty.notation import Algorithm; assert Algorithm.parse("[R,U]").action_count == 4; from twisty.notation import Move; from twisty.puzzle import Binding, Definition, Generator, OrbitTransformation, Puzzle; s = State.identity(d); t = Transformation(d, (OrbitTransformation((0,), (1,)),)); p = Puzzle(Definition("smoke", d, s, (Generator("R", t, "unconditional"),), (Binding(Move("R"), "R"),))); assert p.execute(s, Algorithm.parse("(R)13")).state == t.apply(s); import json; from twisty.puzzle import definition_from_json, definition_to_data; assert definition_from_json(json.dumps(definition_to_data(p.definition))) == p.definition'`.

## Working rules

- Inspect the branch, worktree, relevant contracts and tests before editing.
- Keep source under `src/twisty/`; colocate module-specific tests and keep
  cross-package integration tests in `tests/`.
- Use strict typing; do not use `Any`, unnecessary casts or suppressions to bypass
  the checker. Keep lines within 120 columns.
- Validate external inputs at boundaries. Use deterministic fixtures and
  property-based tests for mathematical laws when applicable.
- Regenerate `uv.lock` with uv, not by hand. Keep credentials and private
  research data out of the public repository.
- Keep scoped, meaningful commits and focused PRs. Prefer rebase-and-merge;
  do not merge, delete, release or deploy without authorization.
- Report the revision, checks actually run, hosted CI status, limitations and
  next action separately.
