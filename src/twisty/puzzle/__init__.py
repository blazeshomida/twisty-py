"""Public provisional puzzle API; importing kernel values does not load notation."""

from typing import TYPE_CHECKING

from ._domain import Domain, Orbit
from ._state import OrbitState, State
from ._transformation import OrbitTransformation, Transformation

if TYPE_CHECKING:
    from ._definition import (
        AttachmentGroup,
        Binding,
        Definition,
        Generator,
        PreserveAttachmentPartition,
        state_from_named,
        transformation_from_named,
    )
    from ._puzzle import (
        ExecutionBudget,
        ExecutionLimitError,
        ExecutionResult,
        GuardedTransformationError,
        IllegalActionError,
        Puzzle,
        UnsupportedActionError,
    )

__all__ = [
    "AttachmentGroup",
    "Binding",
    "Definition",
    "Domain",
    "ExecutionBudget",
    "ExecutionLimitError",
    "ExecutionResult",
    "Generator",
    "GuardedTransformationError",
    "IllegalActionError",
    "Orbit",
    "OrbitState",
    "OrbitTransformation",
    "PreserveAttachmentPartition",
    "Puzzle",
    "State",
    "Transformation",
    "UnsupportedActionError",
    "state_from_named",
    "transformation_from_named",
]

_DEFINITION_EXPORTS = frozenset(
    {
        "AttachmentGroup",
        "Binding",
        "Definition",
        "Generator",
        "PreserveAttachmentPartition",
        "state_from_named",
        "transformation_from_named",
    }
)
_RUNTIME_EXPORTS = frozenset(
    {
        "ExecutionBudget",
        "ExecutionLimitError",
        "ExecutionResult",
        "GuardedTransformationError",
        "IllegalActionError",
        "Puzzle",
        "UnsupportedActionError",
    }
)


def __getattr__(name: str) -> object:
    # Lazy facade is an actual dependency boundary, not a kernel dependency on notation.
    if name in _DEFINITION_EXPORTS:
        from . import _definition

        exports: dict[str, object] = {
            "AttachmentGroup": _definition.AttachmentGroup,
            "Binding": _definition.Binding,
            "Definition": _definition.Definition,
            "Generator": _definition.Generator,
            "PreserveAttachmentPartition": _definition.PreserveAttachmentPartition,
            "state_from_named": _definition.state_from_named,
            "transformation_from_named": _definition.transformation_from_named,
        }
        return exports[name]
    if name in _RUNTIME_EXPORTS:
        from . import _puzzle

        runtime_exports: dict[str, object] = {
            "ExecutionBudget": _puzzle.ExecutionBudget,
            "ExecutionLimitError": _puzzle.ExecutionLimitError,
            "ExecutionResult": _puzzle.ExecutionResult,
            "GuardedTransformationError": _puzzle.GuardedTransformationError,
            "IllegalActionError": _puzzle.IllegalActionError,
            "Puzzle": _puzzle.Puzzle,
            "UnsupportedActionError": _puzzle.UnsupportedActionError,
        }
        return runtime_exports[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__))
