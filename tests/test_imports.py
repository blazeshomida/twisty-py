"""Smoke tests for the installed public package."""

import twisty.puzzle
from twisty import puzzle


def test_puzzle_namespace() -> None:
    assert puzzle is twisty.puzzle
    assert puzzle.__name__ == "twisty.puzzle"


def test_kernel_without_notation() -> None:
    """Verify the dependency boundary in a fresh isolated interpreter."""
    import subprocess
    import sys

    subprocess.run(
        [
            sys.executable,
            "-I",
            "-c",
            'import sys; sys.modules["twisty.notation"] = None; '
            "from twisty.puzzle import Domain, Orbit, State, Transformation; "
            'domain = Domain("independent", (Orbit("dial", 1, 12),)); '
            "state = State.identity(domain); assert Transformation.identity(domain).apply(state) == state",
        ],
        check=True,
    )
