"""Portable AST fixture adapter, deliberately not a public serialization API."""

import json
from pathlib import Path

import pytest

from twisty.notation import (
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
    Node,
    Pause,
    Slash,
)

type Json = str | int | list[Json] | dict[str, Json] | None


def _encode_algorithm(algorithm: Algorithm) -> dict[str, Json]:
    return {"nodes": [_encode_node(node) for node in algorithm]}


def _encode_node(node: Node) -> Json:
    match node:
        case Move(family, amount, inner_layer=inner, outer_layer=outer):
            return {"type": "move", "family": family, "amount": amount, "inner_layer": inner, "outer_layer": outer}
        case LayerPair(top, bottom):
            return {"type": "layer_pair", "top": top, "bottom": bottom}
        case Slash():
            return {"type": "slice"}
        case DialTurn(family, amount):
            return {"type": "dial_turn", "family": family, "amount": amount}
        case DoubleSignTurn(family, direction):
            return {"type": "double_sign_turn", "family": family, "direction": direction}
        case Grouping(algorithm, amount):
            return {"type": "grouping", "algorithm": _encode_algorithm(algorithm), "amount": amount}
        case Commutator(a, b, amount):
            return {"type": "commutator", "a": _encode_algorithm(a), "b": _encode_algorithm(b), "amount": amount}
        case Conjugate(a, b, amount):
            return {"type": "conjugate", "a": _encode_algorithm(a), "b": _encode_algorithm(b), "amount": amount}
        case Pause():
            return {"type": "pause"}
        case Newline():
            return {"type": "newline"}
        case LineComment(text):
            return {"type": "line_comment", "text": text}


def test_portable_ast_shapes() -> None:
    fixtures = Path(__file__).resolve().parents[3] / "spec" / "fixtures" / "notation" / "ast.json"
    cases: list[dict[str, Json]] = json.loads(fixtures.read_text(encoding="utf-8"))
    for case in cases:
        source = case["source"]
        assert isinstance(source, str)
        assert _encode_algorithm(Algorithm.parse(source)) == case["ast"]


def test_depth_constructor_limit() -> None:
    algorithm = Algorithm((Move("R"),))
    for _ in range(64):
        algorithm = algorithm * 1
    with pytest.raises(ValueError, match="nesting"):
        _ = algorithm * 1
    assert algorithm.action_count == 1


def test_bracket_and_comment_constructor_invariants() -> None:
    with pytest.raises(ValueError, match="operands"):
        Commutator(Algorithm(), Algorithm((Move("R"),)))
    with pytest.raises(ValueError, match="operands"):
        Conjugate(Algorithm((Move("R"),)), Algorithm())
    with pytest.raises(ValueError, match="comment"):
        LineComment("one\ntwo")


@pytest.mark.parametrize("source", ["[R, U]2", "[R, U]", "([R, U])", "([R, U])2"])
def test_bracket_format_retains_grouping(source: str) -> None:
    alg = Algorithm.parse(source)
    assert str(alg) == source
    assert Algorithm.parse(str(alg)) == alg
