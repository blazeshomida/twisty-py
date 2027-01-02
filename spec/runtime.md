# Runtime semantics — exploratory portable specification

Read domain.md, state.md, transformation.md, and notation.md first.
Destination-indexed exact coordinates and left-to-right composition are unchanged.
The kernel private implementation modules do not import notation; public facade lazily imports runtime exports. The puzzle runtime
depends on notation, never vice versa.

## Data and construction

A definition has id (puzzle/version identity), domain (coordinate identity and ordered
orbit inventory), initial_state (exact, not necessarily coordinate identity), generators
with unique names and exact transformations, bindings from amount-independent symbolic
keys to generator names, optional layer_pair of two free generators, and attachment groups. Every generator
requires an explicit policy: the literal unconditional or a PreserveAttachmentPartition value.
There is no default, and None is rejected.
Definition id and coordinate_id are distinct: local 3×3 and bandaged 3×3 share the same
domain and transformations but different rules. Domain equality is value equality of the
coordinate id *and* ordered inventory; matching dimensions alone are insufficient.

Named construction receives records with name and typed orbit value, checks duplicate,
missing/unknown names, and reorders according to domain order. Kernel validation enforces
tuples, bijection, length and modulus. Detect duplicate serialized object keys before
deserializing a mapping (new fixtures use array records so duplicates remain detectable).
The separate [declarative boundary](declarative.md) uses named rows. The ordered tuple constructor necessarily
cannot detect swapped same-sized orbits. Do not use a Python hash as portable identity.

See fixtures/runtime/README.md for independent synthetic conformance examples.
Each binding key is a Move, DialTurn, DoubleSignTurn or Slash value. A move key contains family, optional inner_layer and outer_layer.
Binding keys must have positive unit amount or direction because lookup normalizes signed amount to 1; case, prefixes and action
type are preserved. Generator names are references, not notation. Aliases bind multiple
keys to a single generator. Derived static transformations are computed at construction,
e.g. Rw = R.then(M.inverse()), then attached as one explicitly declared generator.
This proposal has no recursive macro language or reference graph: undefined binding
references fail validation; recursive derivation cycles are unrepresentable. Distinguish
atomic definition-level operations from executable macros; a macro would require checked
traversal and explicit inverse semantics if guarded. Never infer that equal ambient transforms
have equal mechanical execution paths.

## Static resolution and structured evaluation

For a Move or DialTurn, resolve the normalized key and raise UnsupportedActionError if
not found, even for amount=0. A DoubleSignTurn binds direction +1 to a declared primitive
and applies its signed inverse for -1. Slash binds only to an order-two transform.
LayerPair(t,b) has a separately declared pair of distinct free, commuting, disjoint-support
generators. Its resolved operation is top.pow(t).then(bottom.pow(b)); it is one atomic
operation where guarded counting applies. No assumptions about geometry are inferred.

Sequence composition is left-to-right. Grouping(body,n) compiles body.pow(n);
commutator(A,B,n) compiles A B A^-1 B^-1, then pow(n); conjugate(A,B,n) compiles
A B A^-1, then pow(n). Annotations are not executable. Amount zero on a grouping
or bracket skips its entire subtree including unsupported leaves (syntax must still parse).
A zero-amount executable leaf requires a known binding but has identity effect.
An algorithm of only annotations/zero-repetition subtrees is identity and accepted.
Unknown actions in cancelling or conjugating nonzero branches cannot escape lookup.
The optimized path visits structure, not the expanded number of leaves, and applies one
composed transform to state. No mechanical guard checks are performed on static definitions.

## State ingestion and reachability

A definition's initial state and each state passed to execute/apply/is_legal
must be exact, structurally valid State values in the compatible domain. This
is not a reachability certificate: the runtime accepts ambient states, including
a lone twisted corner or an impossible attachment configuration. The caller
is responsible for obtaining physically reachable inputs when physical
interpretation is intended. Starting at the supplied initial state and taking
accepted transitions establishes reachability only under the declared policy
model, not under unmodeled geometry or physical constraints. A future
puzzle-specific reachability verifier may strengthen ingestion. No generic
physical verifier is provided; the mathematical kernel is unchanged.

## Guarded operation boundaries

AttachmentGroup contains a frozenset of (orbit name, exact piece identity) pairs. A
preserve_attachment_partition guard declares moving_slots, a frozenset of (orbit, slot)
coordinates. Both record constructors require exact frozensets of exact two-element tuples
with nonblank string orbit names and nonnegative integer (not boolean) indices.
The group constructor requires at least two distinct members; an empty moving partition
is permitted. Definition validates orbit existence and index bounds against its domain.
For every group, locate each piece in current exact state. Its moving membership must
be uniform (all moving or all stationary); otherwise reject. A policy cannot be omitted
or null. A definition with attachment groups must
declare at least one attachment-partition policy, and a partition policy requires
nonempty attachment groups. Mixed guarded and explicitly unconditional operations
are supported (for example paired layers). The declarer is responsible for the
physical truth of any explicit unconditional assertion; numeric tables alone
cannot prove that a free operation or moving partition models its mechanics.
Validate moving partition invariance under the generator and that no mathematically changed
slot lies outside moving_slots (stationary centers may be included). This ensures the
membership test for the inverse generator is equivalent when evaluated on the resulting
state. For Square-1 add the equator singleton to the archived slash partition so its
orientation delta is covered; no attachment includes that slot. Layer-pair moves are
explicitly declared free, based on the selected reachable wedge model, not a general
proof that any disjoint pair is mechanically free.

Programmatic runtime inputs support only the exact built-in Algorithm, action, structure,
and annotation types, with exact tuple node storage. Unlike the notation constructor,
runtime execution does not accept subclasses; preflight checks each nested sequence
and node, including skipped subtrees, before static compilation or guarded traversal.
A type violation raises TypeError (an earlier resource-budget rejection may take precedence).
This preserves agreement with the built-in cached executable traversal without treating
arbitrary Python object behavior as a supported extension or security boundary.

Guarded traversal lazily expands symbolic leaves after action-count budget preflight.
The merged notation iterator prepares an executable-only view at AST construction. Runtime preflights original structure and scheduled traversal visits without expanding; it then uses that iterator directly. Signed amount n
steps through abs(n) primitive operations; negative uses the inverse generator, tested
on the current partition; zero validates binding with no primitive operation. A LayerPair
is one operation (even (0,0)), not two individually checked turns. A Slash is one.
Precheck primitive budget before beginning a leaf. A guarded sequence is rejected on the
first blocked operation; the input state stays immutable, no partial state is returned.
The error includes zero-based action_index and operation_index in executable order.
An ambient transformation inverse is not generally a legal inverse action; the selected
partition guard's symmetry is a special proved property. In a future state-dependent
resolver or different rule, require explicit inverse transition semantics.

A guarded definition disallows transformation() even when the asked algorithm is empty,
because the capability is definition-level. execute() returns exact final state and an
accumulated transformation only after a successful checked execution; that transform has
no legality guarantee from another state. is_legal() returns False only for mechanical
rejection, not bad syntax, missing binding, domain mismatch or budgets. Those errors
propagate so invalid requests cannot masquerade as physical impossibility.

## Error conditions and resource limits

ParseError (notation) covers malformed syntax and invalid symbolic bounds;
UnsupportedActionError covers a syntactically valid but unbound key/pair, including
unsupported prefixes; constructor TypeError/ValueError and KeyError for unknown named
coordinate in some definition validation distinguish bad data, not mechanical failures.
Domain mismatch raises ValueError; IllegalActionError is a mechanical block;
GuardedTransformationError is a missing static capability; ExecutionLimitError is
a resource failure. Dedicated InvalidDefinitionError/InvalidParameterError deferred
until callers need them. All errors leave input state unchanged.

The immutable ExecutionBudget has the following independent limits. All are
nonnegative exact Python integers (not bool). Limits are per call; zero is
a real limit. An exceeded limit raises ExecutionLimitError, never partial success.

| Limit (default) | Accounting |
| --- | --- |
| max_source_length (1,000,000) | Characters of string input, checked before parsing. Supplied AST/action inputs are already constructed. |
| max_nodes (100,000) | Original AST node **occurrences**, including annotations and zero-repetition descendants, checked before execution. Shared subtree references count per occurrence. |
| max_actions (100,000) | Exact expanded executable leaf count, including zero-amount actions; preflight on guarded definitions only. |
| max_visits (10,000,000) | Scheduled entries into sequences (including empty bracket operands) plus visits to executable nodes in the prepared lazy traversal, computed structurally before guarded execution. |
| max_operations (100,000) | Guarded primitive steps: abs(amount) for moves/dials, one for slash/double-sign and an atomic pair (even (0,0)). Checked before resolving each leaf; zero amount validates binding without a step. |
| max_math_work (100,000,000) | Kernel-call work units and guard scans. Applicable to both paths, debited before each calculation. |
| max_integer_bits (4,096) | Bit lengths of domain dimensions/moduli, individual absolute signed amounts (including skipped nodes), and cached exact expanded action count. Checked before execution. |

For visits a sequence costs 1 plus the executable nodes' costs. Each leaf
costs 1. A live grouping costs 1 + abs(amount) * child sequence cost;
commutator costs 1 + abs(amount) * (2*A + 2*B); conjugate costs
1 + abs(amount) * (2*A + B). Dead structures/annotations contribute no
scheduled visits, but do count against max_nodes. Static compilation has
no expanded traversal or primitive count; it is bounded by max_nodes and
math work instead. An early mechanical failure does not waive preflight
limits. Preflight may therefore reject a request before reporting an otherwise
blocked prefix. Operation and math limits are charged incrementally; all
failures discard intermediate results. Source or AST construction is not
budgeted retroactively.

For mathematical work a single identity, composition, inverse or state
application costs W = sum(1 + num_pieces) across the domain's orbits. Unit
positive powers return the supplied transform; negative unit powers cost one
inverse. Other powers cost W times (1 + negative_indicator + popcount(abs(e)) +
max(0, bit_length(abs(e))-1)), matching the existing binary algorithm's
identity, optional inverse, compositions and squarings. A paired operation
charges both powers and their composition. Each attempted partition check
costs W times the total number of attached piece memberships, a conservative
count of scans (name lookup and piece lookup) even when the guard rejects early.
The final application and accumulated transformations are charged as well.
For nonempty inputs, structural preparation and static evaluation each visit
at most max_nodes original node occurrences. No repeated annotation traversal
or expansion is used. Costs are deterministic accounting units, not a wall-clock
or allocation guarantee. Integer intermediates may be larger than input
moduli; exact arithmetic is preserved and the bit limit bounds operand sizes,
not every bit operation. Existing notation independently caps individual
amounts at +/- (2^31-1), nesting at 64, and parsed source/node counts.

This is **not** hostile-input sandboxing. Definition construction (including
validated transforms, hashing, slash order and pair compatibility), programmatic
AST construction, arbitrary text lengths in already constructed values, Python
allocation, hash/equality costs and actual CPU time are outside execution
budgeting; future untrusted loading requires limits at its own ingress. A
result's transformation is mathematical and portable; its successful path is
not a proof of reachability from another input.

Use arbitrary precision for exact action counts and accumulated transformation order;
JSON output writes large count / order as decimal strings. TypeScript BigInt and Rust
checked/big-int representations are necessary where native numeric types overflow.
No portable hash or universal public coordinate ID is fixed. The existing kernel's
orientation/permutation validation and modulus arithmetic remain authoritative.

## Portability boundary

Static arrays, initial states, explicit policies, bindings, attachment groups, binary partitions, and the
two-free-layer resolver configuration are declarative. Each language implements AST
resolution, modular arithmetic, budget accounting, and the partition rule evaluator.
No serialized arbitrary callable. Other mechanisms may require state-dependent
resolution with auxiliary state (frame, pins, latches), non-binary partition rules,
coupled orientation, or non-group transitions. The current data does not qualify those.
