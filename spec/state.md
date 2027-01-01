# State — preliminary portable specification

## Exact labeled state

For each domain orbit of n slots with modulus m, state has `pieces` and `orientation`, ordered arrays of length n. At destination d, pieces[d] is the label of the occupant, and orientation[d] is that occupant's phase relative to this slot's orientation convention. Each label 0..n−1 occurs exactly once. Each phase is an integer 0..m−1. All orbit rows occur in Domain.orbits order. A state is immutable and hashable; it includes its domain. No duplicated or omitted labels, wildcard phases or orientationMod fields.

A serialized state uses a domain object (or an unambiguously resolved domain reference in a future schema) and positional orbit records with snake_case fields. Example of a two-slot orbit with m=3:

```json
{"pieces":[1,0],"orientation":[2,1]}
```

Meaning: slot 0 holds piece 1 phase 2; slot 1 holds piece 0 phase 1.

## Separate concepts

| Concept | Meaning |
|---|---|
| identity-coordinate state | pieces[d]=d, orientation[d]=0 per orbit; constructed by State.identity(domain) |
| puzzle-defined initial state | state supplied by a future puzzle definition; may not be identity coordinates |
| exact labeled state | complete distinct piece identities and orientations |
| observable pattern | projection allowing indistinguishable pieces, omitted/modded orientations, frame equivalence or partial knowledge |
| structurally valid | domain dimensions, permutation, orientation bounds and inventory pass |
| mechanically reachable | a state attainable by legal actions from a specified initial state |

These are not synonyms. A single twisted 3×3 corner is structurally valid in the ambient group but unreachable by conventional moves from solved. A visible solved 4×4 may permute identical-color labeled centers. The kernel does not enforce orientation or parity invariants, legal action histories, shape/attachment admissibility or reachability. Initial-state and solved predicates belong to future puzzle definitions; recognition/case objectives belong elsewhere.

State equality is exact and includes compatible domain. Orientation and labels are never normalized on construction. A valid state stays structurally valid under any ambient transformation of a compatible domain. A runtime wishing to ignore identity distinctions must implement pattern projection/equality with explicit per-piece observable equivalence, orientation moduli, reference frame, and partial-state policy; do not weaken exact state validation.

## Construction and failure behavior

`OrbitState(pieces, orientation)` checks immutable tuple types, a nonempty bijective permutation and nonnegative integer orientation values of matching length. This leaf does not know m; enclosing `State(domain, orbits)` checks exact domain and leaf types, tuple, inventory count, per-row slot count and upper orientation bound. This is a two-stage invariant, not an assertion of domain validity on leaves alone. Tuple row order is authoritative; see domain.md for equal-dimension swap limitation.

`State.identity(domain)` constructs the exact coordinate identity. The explicit constructor is recommended when initial coordinates are known. `state[name]` uses domain.index; unknown name raises KeyError. Type violations (including bool) raise TypeError; structural/numeric constraint failures raise ValueError. No implied conversion or reachability rejection; standard resource failures may propagate. Frozen values prevent ordinary assignment/alias mutation; malicious use of object.__setattr__, reflection, untrusted pickle, or mutation bypasses is outside the contract.
