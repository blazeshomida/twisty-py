"""Cursor-based recursive descent for the preliminary notation grammar."""

from __future__ import annotations

import re

from ._move import MAX_INTEGER, DialTurn, DoubleSignTurn, LayerPair, Move, Slash
from ._nodes import MAX_DEPTH, Algorithm, Commutator, Conjugate, Grouping, LineComment, Newline, Node, Pause

_MAX_SOURCE = 1_000_000
_MAX_NODES = 100_000
_PRIMES = ("'", "\u2019", "\u2032")
_MOVE = re.compile(r"(?:(?:([0-9]+)-)?([0-9]+))?([A-Za-z_]+)")
_DIGITS = re.compile(r"[0-9]+")
_PAIR_START = re.compile(r"\([ \t]*[+-]?[0-9]+[ \t]*,")
_LINE_BREAK = re.compile(r"\r\n|\r|\n")


class ParseError(ValueError):
    """Syntax/resource failure; offset is zero-based, line/column are one-based."""

    def __init__(self, code: str, message: str, source: str, offset: int) -> None:
        self.code = code
        self.offset = offset
        self.line = 1
        line_start = 0
        for match in _LINE_BREAK.finditer(source, 0, offset):
            self.line += 1
            line_start = match.end()
        self.column = offset - line_start + 1
        super().__init__(f"{message} (line {self.line}, column {self.column}, offset {offset})")


class _Parser:
    def __init__(self, source: str) -> None:
        self.source = source
        self.pos = 0
        self.node_count = 0

    def error(self, code: str, message: str, offset: int | None = None) -> ParseError:
        return ParseError(code, message, self.source, self.pos if offset is None else offset)

    def peek(self) -> str:
        return self.source[self.pos : self.pos + 1]

    def take(self, value: str) -> bool:
        if self.source.startswith(value, self.pos):
            self.pos += len(value)
            return True
        return False

    def require(self, value: str) -> None:
        if not self.take(value):
            raise self.error("expected_delimiter", f"Expected {value!r}")

    def horizontal(self) -> bool:
        start = self.pos
        while self.peek() in (" ", "\t"):
            self.pos += 1
        return self.pos != start

    def newline(self) -> bool:
        match = _LINE_BREAK.match(self.source, self.pos)
        if match is None:
            return False
        self.pos = match.end()
        return True

    def integer(self, digits: str, offset: int) -> int:
        # Reject before int() to make the maximum independent of interpreter limits.
        if len(digits) > 10:
            raise self.error("integer_limit", "Integer magnitude exceeds limit", offset)
        if len(digits) > 1 and digits[0] == "0":
            raise self.error("invalid_integer", "Leading zeros are not allowed", offset)
        value = int(digits)
        if value > MAX_INTEGER:
            raise self.error("integer_limit", "Integer magnitude exceeds limit", offset)
        return value

    def digits(self) -> int | None:
        match = _DIGITS.match(self.source, self.pos)
        if match is None:
            return None
        self.pos = match.end()
        return self.integer(match[0], match.start())

    def prime(self) -> bool:
        if self.peek() in _PRIMES:
            self.pos += 1
            return True
        return False

    def amount(self) -> int:
        digits = self.digits()
        amount = 1 if digits is None else digits
        return -amount if self.prime() else amount

    def pair_amount(self) -> int:
        negative = self.take("-")
        if not negative:
            self.take("+")
        amount = self.digits()
        if amount is None:
            raise self.error("expected_integer", "Expected a signed layer-pair integer")
        return -amount if negative else amount

    def layer_pair(self) -> LayerPair:
        self.require("(")
        self.horizontal()
        top = self.pair_amount()
        self.horizontal()
        self.require(",")
        self.horizontal()
        bottom = self.pair_amount()
        self.horizontal()
        self.require(")")
        return LayerPair(top, bottom)

    def move(self) -> Node:
        start = self.pos
        match = _MOVE.match(self.source, self.pos)
        if match is None:
            raise self.error("unexpected_token", "Expected a move, structure or annotation")
        self.pos = match.end()
        outer_text, inner_text, family = match.groups()
        outer = None if outer_text is None else self.integer(outer_text, match.start(1))
        inner = None if inner_text is None else self.integer(inner_text, match.start(2))
        digits = self.digits()
        prime = self.prime()
        suffix = self.peek()
        if suffix in ("+", "-"):
            self.pos += 1
            double = self.take(suffix)
            if outer is not None or inner is not None or prime:
                raise self.error("invalid_suffix", "Sign suffix cannot combine with layers or prime", start)
            if double:
                if digits is not None:
                    raise self.error("invalid_suffix", "Double-sign turn takes no numeric amount", start)
                return DoubleSignTurn(family, 1 if suffix == "+" else -1)
            if digits is None:
                raise self.error("invalid_suffix", "Dial turn requires a numeric amount", start)
            return DialTurn(family, digits if suffix == "+" else -digits)
        amount = 1 if digits is None else digits
        try:
            return Move(family, -amount if prime else amount, inner_layer=inner, outer_layer=outer)
        except ValueError as error:
            raise self.error("invalid_layer", str(error), start) from error

    def node(self, depth: int) -> Node:
        if self.newline():
            return Newline()
        if self.take("//"):
            start = self.pos
            end = _LINE_BREAK.search(self.source, start)
            self.pos = len(self.source) if end is None else end.start()
            comment = LineComment(self.source[start : self.pos])
            self.newline()  # A comment owns its line terminator.
            return comment
        if self.take("/"):
            return Slash()
        if self.take("."):
            return Pause()
        if _PAIR_START.match(self.source, self.pos):
            return self.layer_pair()
        if self.peek() in ("(", "["):
            if depth >= MAX_DEPTH:
                raise self.error("depth_limit", f"Nesting exceeds {MAX_DEPTH}")
            if self.take("("):
                body = self.sequence(")", depth + 1)
                self.require(")")
                return Grouping(body, self.amount())
            self.require("[")
            a = self.sequence(",:]", depth + 1)
            separator = self.peek()
            if separator not in (",", ":"):
                raise self.error("expected_separator", "Expected ',' or ':' in bracket")
            self.pos += 1
            b = self.sequence("]", depth + 1)
            self.require("]")
            if not a.nodes or not b.nodes:
                raise self.error("empty_operand", "Bracket operands must contain a node")
            amount = self.amount()
            return Commutator(a, b, amount) if separator == "," else Conjugate(a, b, amount)
        return self.move()

    def sequence(self, stops: str, depth: int) -> Algorithm:
        nodes: list[Node] = []
        while True:
            separated = self.horizontal()
            next_char = self.peek()
            if not next_char or next_char in stops:
                return Algorithm(tuple(nodes))
            if nodes and not separated and not isinstance(nodes[-1], (LineComment, Newline)):
                previous = nodes[-1]
                slash_after_pair = (
                    isinstance(previous, LayerPair) and next_char == "/" and not self.source.startswith("//", self.pos)
                )
                pair_after_slash = isinstance(previous, Slash) and _PAIR_START.match(self.source, self.pos)
                if next_char not in ("\r", "\n") and not slash_after_pair and not pair_after_slash:
                    raise self.error("missing_separator", "Expected whitespace between nodes")
            self.node_count += 1
            if self.node_count > _MAX_NODES:
                raise self.error("node_limit", f"More than {_MAX_NODES} nodes")
            nodes.append(self.node(depth))


def _validate_source(source: object) -> None:
    if not isinstance(source, str):
        raise TypeError("source must be str")


def parse_algorithm(source: str) -> Algorithm:
    """Parse a complete source string, never a partial prefix."""
    _validate_source(source)
    if len(source) > _MAX_SOURCE:
        raise ParseError("source_limit", f"Source exceeds {_MAX_SOURCE} characters", source, _MAX_SOURCE)
    parser = _Parser(source)
    return parser.sequence("", 0)
