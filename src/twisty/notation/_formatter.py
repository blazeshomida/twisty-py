"""Deterministic notation formatting; deliberately not source reproduction."""

from ._move import amount_suffix
from ._nodes import Algorithm, Commutator, Conjugate, Grouping, LineComment, Newline, Node, Pause


def _format_node(node: Node) -> str:
    match node:
        case Grouping(algorithm, amount):
            return f"({format_algorithm(algorithm)}){amount_suffix(amount)}"
        case Commutator(a, b, amount):
            return f"[{format_algorithm(a)}, {format_algorithm(b)}]{amount_suffix(amount)}"
        case Conjugate(a, b, amount):
            return f"[{format_algorithm(a)}: {format_algorithm(b)}]{amount_suffix(amount)}"
        case Newline():
            return "\n"
        case LineComment(text):
            return f"//{text}\n"
        case Pause():
            return "."
        case _:
            return str(node)


def format_algorithm(algorithm: Algorithm) -> str:
    pieces: list[str] = []
    at_line_start = True
    for node in algorithm:
        if not at_line_start and not isinstance(node, Newline):
            pieces.append(" ")
        pieces.append(_format_node(node))
        at_line_start = isinstance(node, (Newline, LineComment))
    return "".join(pieces)
