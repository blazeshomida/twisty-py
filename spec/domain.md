# Domain — preliminary portable specification

Status: review candidate, not a frozen puzzle definition schema. The model describes a coordinate system, not a physical puzzle.

## Terms and representation

An **orbit** is a set of slots that share a piece labeling and a cyclic orientation space. In this kernel an orbit need not be transitive under a particular puzzle's physical move set. For example, a fixed dial may be a singleton orbit.

An **orbit declaration** has three fields:

| Field | Type | Constraint |
|---|---|---|
| name | string | Nonblank, case-sensitive; unique within domain |
| num_pieces | integer | Positive; slot and piece coordinates 0 through n−1 |
| num_orientations | integer | Positive modulus m; orientation coordinates 0 through m−1 |

A domain consists of a nonblank opaque coordinate_id and a nonempty ordered sequence of declarations. No sorting or case normalization is performed. The input sequence is the authoritative order, including on serialization. Example (illustrative namespace, not accepted canonical ID):

```json
{
  "coordinate_id": "example:3x3x3-v1",
  "orbits": [
    {"name": "corners", "num_pieces": 8, "num_orientations": 3},
    {"name": "edges", "num_pieces": 12, "num_orientations": 2},
    {"name": "centers", "num_pieces": 6, "num_orientations": 1}
  ]
}
```

Here the center modulus 1 intentionally omits axial orientation; it shares neither the full KPuzzle 3×3 coordinate ID nor the local geometric archive's fixed singleton center convention.

## Compatibility

Compatible iff coordinate_id and the entire ordered orbit inventory compare exactly. Two independently constructed domains may be equal. Equal dimensions alone, identical move names, or equal physical puzzle names are insufficient. Coordinate identity must cover indexing of slots/pieces, orientation zero and direction, orbit segmentation and order. The kernel cannot verify that an externally supplied ID truthfully identifies those conventions. Registry owners must allocate IDs and reject conflicting definitions; a coordinate migration requires an explicit, verified adapter, not relabeling a string.

Coordinate equality is not puzzle-definition identity: separate mechanical rules, initial states, move sets and objectives may intentionally share one coordinate domain. Conversely different coordinate conventions of the same physical puzzle are incompatible. Archived replay and native KPuzzle use deliberately different IDs. IDs are provisional; no global canonical naming policy or compatibility registry introduced.

Order is positional; a state or transformation row has no redundant orbit name. Swapping rows with equal size and modulus is structurally undetectable, even if it means the wrong thing to a caller. Named-input loaders should resolve names against the ordered definitions and then construct tuples. Distinguish this from comparing two different ordered domains, which is rejected.

## Python realization

`Orbit`, `Domain`: frozen slotted dataclasses, no inheritance or external dependencies. `Orbit` is concise within `twisty.puzzle`; `OrbitDefinition` would make the role clearer in a larger definition API, but defer renaming until a consumer demonstrates ambiguity. No aliases yet. Objects, tuples and elements are checked for exact built-in/class types; no list coercion; reject bool and int subclasses. Python dataclass equality and hashes include full contents. Hashes are process/runtime-specific, not serialization IDs. Use the structural fields for persistent equality or an independently specified digest.

`domain.index(name)` returns zero-based index; absent key raises KeyError, non-string key TypeError. Initial implementation linearly searches; a cache requires evidence of repeated lookup overhead and must not compromise immutable hash/equality semantics.

## Integer interop

Logical coordinates, dimensions, moduli, exponents and orders are mathematical integers. Python ints are unbounded apart from resources; constructing a huge slot array is still bounded by memory. No claim that all dimensions are practically allocatable. Portable examples use JSON numbers for safe-range coordinates/dimensions and canonical decimal **strings** for signed exponents and positive orders. For general serialization, specify a versioned encoding and range before shipping: either exact safe-range integer coordinates in JSON or decimal-string encoding for larger coordinates/moduli. Reject floats, booleans, NaN and lossy conversions, and reject unsupported range/overflow explicitly. Do not use JSON numbers for arbitrary-precision orders.

A TypeScript port should use safe integer indices and validate arrays; use bigint for exponents, LCM/order, and modular intermediate sums when Number addition cannot be exact. A Rust port should check usize conversions and allocations; use checked arithmetic or arbitrary-precision integer types for general exponents/orders. Native u64/u128 cannot cover arbitrary valid values.
