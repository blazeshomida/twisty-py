"""Immutable symbolic actions. Mechanical interpretation belongs to a resolver."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

MAX_INTEGER = 2**31 - 1
_FAMILY_PATTERN = re.compile(r"[A-Za-z_][A-Za-z_]*")


def validate_integer(value: object, name: str, *, minimum: int = -MAX_INTEGER) -> None:
    if type(value) is not int or not minimum <= value <= MAX_INTEGER:
        raise ValueError(f"{name} must be an integer in [{minimum}, {MAX_INTEGER}]")


def _validate_family(family: object) -> None:
    if not isinstance(family, str) or not _FAMILY_PATTERN.fullmatch(family):
        raise ValueError("family must be a nonempty ASCII letter/underscore identifier")


def amount_suffix(amount: int) -> str:
    magnitude = abs(amount)
    return ("" if magnitude == 1 else str(magnitude)) + ("'" if amount < 0 else "")


@dataclass(frozen=True, slots=True)
class Move:
    """A case-sensitive conventional turn with optional layer prefixes."""

    family: str
    amount: int = 1
    inner_layer: int | None = field(default=None, kw_only=True)
    outer_layer: int | None = field(default=None, kw_only=True)

    def __post_init__(self) -> None:
        _validate_family(self.family)
        validate_integer(self.amount, "amount")
        if self.inner_layer is not None:
            validate_integer(self.inner_layer, "inner_layer", minimum=1)
        if self.outer_layer is not None:
            validate_integer(self.outer_layer, "outer_layer", minimum=1)
            if self.inner_layer is None or self.outer_layer >= self.inner_layer:
                raise ValueError("outer_layer must be strictly smaller than inner_layer")

    def inverse(self) -> Move:
        return Move(self.family, -self.amount, inner_layer=self.inner_layer, outer_layer=self.outer_layer)

    def __str__(self) -> str:
        prefix = "" if self.inner_layer is None else str(self.inner_layer)
        if self.outer_layer is not None:
            prefix = f"{self.outer_layer}-{prefix}"
        return prefix + self.family + amount_suffix(self.amount)


@dataclass(frozen=True, slots=True)
class LayerPair:
    """An atomic paired layer action, not two independently checked turns."""

    top: int
    bottom: int

    def __post_init__(self) -> None:
        validate_integer(self.top, "top")
        validate_integer(self.bottom, "bottom")

    def inverse(self) -> LayerPair:
        return LayerPair(-self.top, -self.bottom)

    def __str__(self) -> str:
        return f"({self.top}, {self.bottom})"


@dataclass(frozen=True, slots=True)
class Slash:
    """The Square-1 slash symbol; its notation defines a half-turn."""

    def inverse(self) -> Slash:
        return self

    def __str__(self) -> str:
        return "/"


@dataclass(frozen=True, slots=True)
class DialTurn:
    """A numeric sign-suffix action (Clock-style). Zero has no direction."""

    family: str
    amount: int

    def __post_init__(self) -> None:
        _validate_family(self.family)
        validate_integer(self.amount, "amount")

    def inverse(self) -> DialTurn:
        return DialTurn(self.family, -self.amount)

    def __str__(self) -> str:
        return f"{self.family}{abs(self.amount)}{'-' if self.amount < 0 else '+'}"


@dataclass(frozen=True, slots=True)
class DoubleSignTurn:
    """A ++/-- action (Megaminx scrambling-style), distinct from a face turn."""

    family: str
    direction: Literal[-1, 1]

    def __post_init__(self) -> None:
        _validate_family(self.family)
        validate_integer(self.direction, "direction")
        if self.direction not in (-1, 1):
            raise ValueError("direction must be -1 or 1")

    def inverse(self) -> DoubleSignTurn:
        return DoubleSignTurn(self.family, -1 if self.direction == 1 else 1)

    def __str__(self) -> str:
        return self.family + ("++" if self.direction == 1 else "--")


Action = Move | LayerPair | Slash | DialTurn | DoubleSignTurn
