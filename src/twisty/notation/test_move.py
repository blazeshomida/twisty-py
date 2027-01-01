import pytest

from twisty.notation import DialTurn, DoubleSignTurn, LayerPair, Move, Slash


@pytest.mark.parametrize(
    ("action", "canonical", "inverse"),
    [
        (Move("R"), "R", "R'"),
        (Move("R", 2), "R2", "R2'"),
        (Move("r", -1), "r'", "r"),
        (Move("Rw", 1, inner_layer=3), "3Rw", "3Rw'"),
        (Move("Rw", 1, inner_layer=3, outer_layer=2), "2-3Rw", "2-3Rw'"),
        (Move("M", 0), "M0", "M0"),
        (LayerPair(1, -3), "(1, -3)", "(-1, 3)"),
        (LayerPair(0, 0), "(0, 0)", "(0, 0)"),
        (Slash(), "/", "/"),
        (DialTurn("UR", -3), "UR3-", "UR3+"),
        (DialTurn("ALL", 0), "ALL0+", "ALL0+"),
        (DoubleSignTurn("D", -1), "D--", "D++"),
    ],
)
def test_symbolic_actions(
    action: Move | LayerPair | Slash | DialTurn | DoubleSignTurn, canonical: str, inverse: str
) -> None:
    assert str(action) == canonical
    assert str(action.inverse()) == inverse
    assert action.inverse().inverse() == action
    assert hash(action.inverse().inverse()) == hash(action)


@pytest.mark.parametrize("family", ["", "R2", "R U", "/", "é", "R+"])
def test_invalid_family(family: str) -> None:
    with pytest.raises(ValueError):
        Move(family)


@pytest.mark.parametrize(("inner", "outer"), [(0, None), (None, 1), (2, 3), (2, 2), (-1, None)])
def test_invalid_layer(inner: int | None, outer: int | None) -> None:
    with pytest.raises(ValueError):
        Move("Rw", inner_layer=inner, outer_layer=outer)


def test_integer_limit() -> None:
    with pytest.raises(ValueError):
        Move("R", 2**31)
    with pytest.raises(ValueError):
        LayerPair(0, -(2**31))
    with pytest.raises(ValueError):
        DialTurn("UR", 2**31)
