"""Structural validation shared by state and transformation coordinates."""


def validate_permutation(permutation: tuple[int, ...]) -> int:
    """Validate an exact tuple before inspecting it; return its slot count."""
    if type(permutation) is not tuple:
        raise TypeError("permutation must be a tuple")
    size = len(permutation)
    if size == 0:
        raise ValueError("permutation must be nonempty")
    if any(type(value) is not int for value in permutation):
        raise TypeError("permutation coordinates must be integers (not bool)")
    if any(not 0 <= value < size for value in permutation):
        raise ValueError("permutation coordinates out of range")
    if len(set(permutation)) != size:
        raise ValueError("permutation must be bijective")
    return size


def validate_orientation(orientation: tuple[int, ...], size: int) -> None:
    """Check leaf shape and integer coordinates; the enclosing domain supplies modulus."""
    if type(orientation) is not tuple:
        raise TypeError("orientation must be a tuple")
    if len(orientation) != size:
        raise ValueError("orientation length must match permutation")
    if any(type(value) is not int for value in orientation):
        raise TypeError("orientation coordinates must be integers (not bool)")
    if any(value < 0 for value in orientation):
        raise ValueError("orientation coordinates must be nonnegative")


def validate_dimensions(orientation: tuple[int, ...], size: int, modulus: int) -> None:
    if len(orientation) != size:
        raise ValueError("orbit coordinates do not match domain size")
    if any(value >= modulus for value in orientation):
        raise ValueError("orientation coordinate out of domain range")
