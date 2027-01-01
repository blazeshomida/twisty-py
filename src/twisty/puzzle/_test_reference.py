"""Independent finite-set oracle: forward permutation of (slot, orientation) points.

Only used in tests. No kernel composition, inverse, power or order formula is reused.
"""

from dataclasses import dataclass
from itertools import permutations, product

from . import Domain, OrbitState, OrbitTransformation, State, Transformation

type Image = tuple[int, ...]


@dataclass(frozen=True)
class Reference:
    domain: Domain
    images: tuple[Image, ...]

    @classmethod
    def from_transformation(cls, t: Transformation) -> Reference:
        images: list[Image] = []
        for d, orbit in zip(t.domain.orbits, t.orbits, strict=True):
            points: list[int] = []
            m = d.num_orientations
            for source in range(d.num_pieces):
                destination = orbit.permutation.index(source)
                for phase in range(m):
                    points.append(destination * m + (phase + orbit.orientation_delta[destination]) % m)
            images.append(tuple(points))
        return cls(t.domain, tuple(images))

    def to_transformation(self) -> Transformation:
        result: list[OrbitTransformation] = []
        for d, image in zip(self.domain.orbits, self.images, strict=True):
            m = d.num_orientations
            inverse = {destination: source for source, destination in enumerate(image)}
            p: list[int] = []
            delta: list[int] = []
            for destination in range(d.num_pieces):
                source, phase = divmod(inverse[destination * m], m)
                p.append(source)
                # Find the forward image of that source at orientation zero.
                delta.append(image[source * m] % m)
                assert (phase + delta[-1]) % m == 0
            result.append(OrbitTransformation(tuple(p), tuple(delta)))
        return Transformation(self.domain, tuple(result))

    def identity(self) -> Reference:
        return Reference(self.domain, tuple(tuple(range(len(image))) for image in self.images))

    def then(self, other: Reference) -> Reference:
        return Reference(
            self.domain,
            tuple(tuple(b[point] for point in a) for a, b in zip(self.images, other.images, strict=True)),
        )

    def inverse(self) -> Reference:
        return Reference(self.domain, tuple(tuple(image.index(i) for i in range(len(image))) for image in self.images))

    def pow(self, exponent: int) -> Reference:
        base = self.inverse() if exponent < 0 else self
        result = self.identity()
        for _ in range(abs(exponent)):
            result = result.then(base)
        return result

    def order(self) -> int:
        identity = self.identity()
        result = self
        count = 1
        while result != identity:
            result = result.then(self)
            count += 1
        return count

    def apply(self, state: State) -> State:
        result: list[OrbitState] = []
        for d, image, orbit in zip(self.domain.orbits, self.images, state.orbits, strict=True):
            m = d.num_orientations
            pieces = [-1] * d.num_pieces
            orientations = [-1] * d.num_pieces
            for source, (piece, phase) in enumerate(zip(orbit.pieces, orbit.orientation, strict=True)):
                destination, new_phase = divmod(image[source * m + phase], m)
                pieces[destination] = piece
                orientations[destination] = new_phase
            result.append(OrbitState(tuple(pieces), tuple(orientations)))
        return State(self.domain, tuple(result))


def enumerate_group(domain: Domain) -> tuple[Transformation, ...]:
    choices: list[tuple[OrbitTransformation, ...]] = []
    for d in domain.orbits:
        choices.append(
            tuple(
                OrbitTransformation(p, delta)
                for p in permutations(range(d.num_pieces))
                for delta in product(range(d.num_orientations), repeat=d.num_pieces)
            )
        )
    return tuple(Transformation(domain, orbits) for orbits in product(*choices))
