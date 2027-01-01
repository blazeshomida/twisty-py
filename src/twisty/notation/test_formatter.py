import pytest

from twisty.notation import Algorithm, Grouping, LineComment, Move, Newline, Slash


@pytest.mark.parametrize(
    "source", ["[R // left\n, U]", "(R // end\n)2", "R\r\nU", "(1,-3)/", "R\u2032 U\u2019", "R // end"]
)
def test_canonical_roundtrip(source: str) -> None:
    algorithm = Algorithm.parse(source)
    assert Algorithm.parse(str(algorithm)) == algorithm
    assert Algorithm.parse(str(algorithm.inverse())) == algorithm.inverse()


def test_comment_boundary() -> None:
    algorithm = Algorithm((LineComment(" note"), Newline(), Move("R")))
    assert str(algorithm) == "// note\n\nR"
    assert Algorithm.parse(str(algorithm)) == algorithm
    grouped = Algorithm((Grouping(Algorithm((LineComment(" end"),))), Slash()))
    assert Algorithm.parse(str(grouped)) == grouped


def test_keyword_layers() -> None:
    assert Move("Rw", inner_layer=3, outer_layer=2).inverse() == Move("Rw", -1, inner_layer=3, outer_layer=2)
    assert Move.__match_args__ == ("family", "amount")
