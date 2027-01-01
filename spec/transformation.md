# Transformation — preliminary portable specification

## Definition and direction

Given a domain, a transformation has one row per orbit, in domain order. Each row has snake_case fields `permutation` and `orientation_delta` with the same structural constraints as state piece/orientation coordinates. Each is indexed by destination. Let n be number of slots, m orientation modulus, P a permutation, and D a canonical modular delta. Let state arrays be p and o.

For destination d:

```text
new_pieces[d]      = p[P[d]]
new_orientation[d] = (o[P[d]] + D[d]) mod m
```

The mod operation means the least nonnegative residue, including for negative intermediates. A language whose remainder operator may be negative must use Euclidean modulo (e.g. Rust rem_euclid or a checked canonicalizer). m=1 forces zero deltas. Inputs must already be canonical; adapters may normalize explicitly when importing a documented convention, never silently in the kernel.

## Identity and composition

Identity P[d]=d, D[d]=0. It leaves all state coordinates unchanged.

A.then(B) means A first, B second. Substitute the state update for A into B:

```text
AB.P[d] = A.P[B.P[d]]
AB.D[d] = (A.D[B.P[d]] + B.D[d]) mod m
```

Thus A.then(B).apply(s) == B.apply(A.apply(s)). This is execution order, while ordinary function notation writes B ∘ A. Transformations need not commute. Associativity follows from function composition, or substitution of three permutations and modular addition. Identity is two-sided. No multiplication operators introduced; explicit methods avoid a left/right ambiguity.

## Inverse

For every destination d set Q[P[d]]=d. Then Q=P⁻¹. Set inverse delta E[j]=−D[Q[j]] mod m. Substitution yields original piece labels and phases in either composition order. Inversion is linear in number of slots and does not depend on reachable moves or legal inverse actions. An inverse transformation need not correspond to an allowed symbolic action.

## Integral powers

Use identity for zero. Negative exponent uses the inverse and absolute exponent. Positive exponent can be evaluated by binary exponentiation (square the base, compose it when the bit is set). Because these are powers of a single element, they commute with each other despite general noncommutativity. Number of compositions is O(log |e|), using exact integer arithmetic. Python does not reduce by order automatically; this avoids computing order for ordinary short exponents and prevents hidden policy choices. Very large exponent bit-length still costs resources; runtime will need explicit algorithm budgets.

## Order: derivation and proof of minimality

Take a permutation cycle d0, d1=P[d0], ..., dk=d0 of length k. The piece label is returned to the original slot only after a multiple of k applications. After exactly k applications every coordinate in that cycle has accumulated the same sum s=sum(D[di], i=0..k−1) modulo m. After k·q applications, phases are restored iff q·s ≡ 0 (mod m).

Let g=gcd(m,s); write m=g·m' and s=g·s'. Then gcd(m',s')=1. Hence m divides q·s iff m' divides q. The smallest positive q is m/g. The cycle contributes precisely

```text
k * (m / gcd(m,s))
```

including s=0 (factor 1) and m=1. For a whole orbit all disjoint cycles must return simultaneously; take their least common multiple. Across independent orbits also take the least common multiple. This proves exact minimal order, not merely an upper bound. Use integer gcd and lcm, no floating-point division. Iterating visited slots is O(total slots) ignoring integer arithmetic bit costs; memory O(max orbit size) plus the order integer. Large LCMs can exceed all machine integers; compute with bigint or checked/arbitrary-precision arithmetic. For instance, singleton orientations of moduli 1,000,000,007, 1,000,000,009 and 1,000,000,033 have order their product, a 90-bit value. Do not use JS Number or unchecked Rust u64 for it.

## Independent forward-image model

Each orbit acts on n·m points (source slot, phase). Map a source i to destination j where P[j]=i; map phase h to (h+D[j]) mod m. This is a permutation of the expanded finite set of points. Composition in execution order follows forward images (second[first[point]]) rather than the destination-indexed arrays. Inversion finds predecessors in this expanded permutation. Powers are repeated composition and minimum order is measured by first return to the identity, without using the cycle formula.

The forward model is faithful because the destination and zero-phase image recover P and D. Test it exhaustively on small n,m; it is intentionally not the performance implementation and must not allocate expanded vectors when m is huge. Independent direct evaluation of phase-only large orders complements it. This is an ambient direct product of cyclic wreath products C_m wr S_n (equivalently C_m^n semidirect S_n). The group acts freely on exact fully labeled states with full phases: fixing one exact state forces P identity by unique labels, then D zero. Therefore any such state's return period under repeated unchecked application equals transformation order. Observable patterns may have smaller periods because labels/phases are collapsed. Mechanical execution can be blocked before any algebraic return.

## Structural validation and errors

`OrbitTransformation` validates tuple, permutation/bijection and nonnegative same-length integer deltas. `Transformation` validates domain, row count/types and domain bounds. Equal domain is required by apply/then; mismatched coordinate identity or orbit inventory raises ValueError before computation. Wrong types raise TypeError; invalid lengths, duplicate labels, out-of-range coordinates and incompatible domains raise ValueError. Unknown names raise KeyError. `pow` accepts exact Python int only, not bool/float/string/int subclass. `is_identity()` checks exact identity. Results are new validated immutable values (equal domains need not be the same object). Orbit-level operations are private implementation concerns at this stage; independent leaf operations would need an explicit modulus and compatibility contract.

## Limitations and future integration

A fixed finite collection of cyclic oriented-orbit permutations represents many puzzle movements (including heterogeneous orbit counts and singleton orientations). It does not imply arbitrary mechanical puzzles have fixed global bijective move actions. Noncyclic orientation groups, transformations that change orbit membership or number of slots, state-dependent orientation coupling, configurations without a finite suitable decomposition, noninvertible actions, collisions, arbitrary shape change, bandages/jumbling and compound gear linkage may require extended state or a different abstraction. Square-1 archive uses atomic wedges and external guards; Clock archive resolves controls to dial translations but omits pin/frame state. Model applicability is a hypothesis per puzzle, not a universal claim.

Future static runtime: parse Algorithm independently, resolve moves to transformations in a versioned domain, compose/power recursively; evaluate commutators/conjugates using inverses. Future guarded runtime: consume lazy atomic actions, resolve each from current state, check intermediate mechanics, then apply its raw transformation. No attempt to treat an unchecked macro transform as a legal path. The kernel should not depend on notation, definition loading, rendering, search or geometry. No public definition schema or canonical coordinate IDs frozen here.

References: [Encyclopedia of Mathematics: permutation group](https://encyclopediaofmath.org/wiki/Permutation_group) (faithful permutation actions, wreath products); [KPuzzle API](https://js.cubing.net/cubing/kpuzzle/) (transformations, patterns, repetitionOrder); cubing.js 0.66.1 source revision 8544249ff1e662557df912065a26b5f90f4df574. The formulas above are derived independently; prototype research scripts (not distributed with this package) exercise the pinned runtime's API as an oracle, not a copied implementation.
