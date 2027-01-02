# Declarative definition construction (provisional v1)

Read [runtime](runtime.md), [domain](domain.md), [state](state.md), and
[transformation](transformation.md) first. This describes a narrow external input
boundary; it is **not** a stable schema, catalog, geometry description, or
physical reachability certificate. The loaded value is the existing immutable
`Definition`, not a second puzzle representation.

## API and decisions

- `definition_from_data(data, *, limits=DefinitionLimits()) -> Definition` accepts
  an already decoded JSON-compatible tree of exact built-in dict/list/string/int/null
  values (no subclasses, bools, floats, tuples, custom mappings or cyclic trees).
  This deliberately limits the supported Python object boundary; it is not a
  general hostile-object sandbox. Duplicate keys already collapsed by a caller's
  decoder cannot be recovered.
- `definition_from_json(source, *, limits=DefinitionLimits()) -> Definition`
  accepts UTF-8 bytes or Unicode text; use it when JSON duplicate-key and lexical
  number validation matter. No BOM, comments, nonfinite tokens, or float syntax,
  even integral-looking decimals or exponents. JSON integer -0 denotes 0.
- `definition_to_data(definition) -> dict` produces a fresh deterministic ordinary
  JSON-compatible tree, with all fields explicit. Serialization to bytes uses
  standard-library JSON (e.g. `json.dumps(data, ensure_ascii=False, separators=(",", ":"))`).
  No canonical byte/hash/signature promise or dedicated file API. A caller can
  read a bounded file with `file.read(limits.max_bytes + 1)`; do not use an
  unbounded read for untrusted files. File errors belong to the caller.
- The encoder is for valid runtime Definitions and rejects nonportable dimensions
  and surrogate-containing identifiers. It does not enforce decoder workload
  limits on trusted programmatic objects; choose adequate ingestion limits for
  larger serialized definitions. Format integers have a fixed portable range
  of -2,147,483,647 through 2,147,483,647 inclusive, independent of Python's
  larger integers. All stored coordinates and dimensions must satisfy the kernel.
- No recursive macros or expressions: a derived move is represented by its
  already composed, full primitive transformation and explicit policy. Producers
  (e.g. future geometry compiler) may compose transformations first. Numeric
  equivalence does not prove a mechanically legal execution path.

Kernel imports remain notation-independent. Declarative helpers are lazily
exported through `twisty.puzzle`; they depend on runtime definition and notation.

## Objects and arrays

All fields listed in each record are required; every extra field is an error.
All identifiers are nonblank Unicode scalar strings; exact case and whitespace
in identifiers are preserved. Binding action tokens are constrained separately.

```json
{
  "schema_version": 1,
  "id": "demo",
  "coordinate_id": "demo-slots-v1",
  "orbits": [{"name": "dial", "num_pieces": 1, "num_orientations": 12}],
  "initial_state": [{"orbit": "dial", "pieces": [0], "orientation": [4]}],
  "generators": [{
    "name": "turn",
    "transformation": [{"orbit": "dial", "permutation": [0], "orientation_delta": [1]}],
    "policy": {"kind": "unconditional"}
  }],
  "bindings": [
    {"action": "R", "generator": "turn"},
    {"action": "r", "generator": "turn"}
  ],
  "attachments": [],
  "layer_pair": null
}
```

The schema integer is separate from puzzle identity and coordinate identity.
Orbit declaration order is authoritative and part of domain compatibility.
Initial state and each transformation supply exactly one named row per orbit;
rows may appear in any order, but duplicate/missing/unknown rows are rejected.
Coordinates within each row are in destination-slot order: permutation at d gives
source slot, orientation_delta at d is added modulo the declared modulus.
Labeled states and transformations use the existing kernel checks for bijection,
dimensions and modular orientation. Explicit initial state need not be identity.
The named records prevent accidental interchange of similarly sized orbits.

Generator names are unique. Bindings name an existing generator; aliases are
separate binding records referring to the same name. Each action must be one
canonical, positive-unit, case-sensitive built-in notation token as formatted
by the notation subsystem (e.g. R, Rw, 2Rw, UR1+, R++, /). No whitespace, comments,
groupings, sequences, explicit noncanonical R1, negative or zero unit,
or LayerPair token is accepted as a key. Existing Definition enforces slash
order two and binding validity. Atomic layer_pair is either null or
`["top-generator", "bottom-generator"]`; existing runtime requires distinct,
unconditional, commuting, disjoint-support generators.

Each policy is exactly one of:

- `{"kind":"unconditional"}`
- `{"kind":"preserve_attachment_partition","moving_slots":[["orbit",0], ...]}`

Attachments is an ordered array of groups; each group is an array of at least
two distinct labeled piece coordinates `["orbit", index]`. Moving slots name
slots, not piece identities. Duplicate coordinates within a group or partition
are rejected before converting to frozenset. Existing Definition validates
orbit membership and bounds, guard coverage/invariance, presence of attachments
for guarded operations and the explicit-policy requirement. Unconditional is an
author assertion; exact structural validity cannot establish actual physical
reachability, determine geometry, or model arbitrary controls.

## Error contract

`DefinitionDataError(ValueError)` carries `code` and `path` (human-readable
field/index location; "$" means document or cross-record invariant). Codes
are provisional: shape (wrong JSON kind), field (missing/unknown), duplicate
(duplicate object key, identifier, binding, coordinate or named row),
reference (unknown target), value (malformed/domain-invalid value), version
(unsupported schema), json (syntax, UTF-8, forbidden numeric lexical syntax),
limit (workload or portable integer bounds). Constructors retain the original
exception as cause where wrapped. An earlier resource limit can precede a
more specific validation error; errors are fail-fast, not an exhaustive list.
JSON duplicate keys are reported at "$" with offending key. Some cross-record
constraints report "$" and existing Definition's diagnostic. No malformed
input is silently corrected. Caller-owned data and returned serialized data
are isolated from the loaded immutable value.

## Load resource limits

Default limits are per call, nonnegative exact integers; max_depth additionally
cannot exceed 64. They are independent of ExecutionBudget. Applications may
choose tighter limits or raise them except the depth and fixed integer range.

| Field | Default | Accounting / enforcement |
|---|---:|---|
| max_bytes | 4,194,304 | UTF-8 bytes before JSON decoding; not applicable to already decoded data |
| max_depth | 16 | nested object/array count (root object depth 1); lexical scan before JSON parsing, structural pass for both entry points |
| max_values | 1,000,000 | every object, key, array and scalar occurrence; checked before visiting children; reused references count per occurrence |
| max_text_chars | 1,000,000 | Unicode scalar characters in all keys and strings |
| max_name_length | 256 | characters of each declared identifier or binding token |
| max_orbits | 64 | count of orbit declarations |
| max_slots | 4,096 | total declared slots, all orbits |
| max_generators | 256 | generator records |
| max_bindings | 512 | binding records |
| max_attachments | 256 | attachment groups |
| max_coordinates | 500,000 | 2 × total slots × (1 + generator count), plus 2 entries per attachment member and moving-slot reference; preflight before state/transformation or attachment allocation |

Integer token length is checked before integer conversion and numeric range
before construction. The UTF-8 byte ceiling and lexical depth bound decoder
allocation and recursion; decoded tree size is checked after standard-library
JSON decoding, before mathematical object construction. Already decoded data
has already occupied caller memory. Structure inspection is O(visited values
and text), with bounded depth and no expansion of symbolic algorithms; a cycle
fails on depth. Dense coordinate validation is linear in declared entries
(kernel validates permutations and orientations; limits apply before tuple
conversion). Sparse membership validation also includes domain lookup and
partition coverage work; named rows are resolved by name. Runtime Definition
may compute slash order using cycle lengths and LCM and validate commuting
pair transformations. These finite structural limits do not bound CPU time
precisely, peak RSS, I/O, arbitrary Python object tampering or future execution.
The decoder still allocates a bounded-by-byte-size intermediate tree; do not
treat this as a hardened streaming parser or hostile-input sandbox.

## Determinism and conformance

Encoder emits keys in documented order, named rows in domain order, and retains
the runtime tuple order of generators, bindings and attachment groups. Set
members are sorted lexicographically by Unicode scalar orbit name then integer
index. Input object key insertion order is not semantically significant.
Order of the declared orbits, generator/binding arrays and attachment groups is
preserved for exact Definition equality. No hash is a portable ID. For a
representable Definition within selected decode limits, decode(encode(d)) == d.
Encoder/decoder equality is supplemented by independent execution fixtures.

See [portable fixtures](fixtures/declarative/README.md). Native 3×3,
bandaged 3×3, Square-1 and fixed-frame Clock were tested using private
qualification archives; their upstream-derived arrays are intentionally
excluded from the public package. No catalog, stable coordinate IDs,
persistent Clock state, shape-specific reachability, geometry or cross-language
implementations are included.
