# Twisty notation — preliminary portable contract (draft 0.1)

**Status: review candidate, not a frozen public contract.** Independent of puzzle definitions,
geometry, state, legality, transformation composition, metrics and solving.

## 1. Syntax and lexical policy

The accompanying EBNF describes lexical forms. These additional rules disambiguate it:

- Consume the complete input, including trailing whitespace. SPACE and TAB separate nodes;
  CRLF, LF and CR are individual logical newlines. Other whitespace is not implicitly accepted.
- A family is a maximal, case-sensitive ASCII letter/underscore run. Thus `RUR` is one
  unknown symbolic family, not three turns. `R2U` is rejected. Family recognition and aliases
  belong to a puzzle resolver. An identifier such as `U_SQ_` has no special meaning here.
- Distinct nodes need horizontal whitespace or a line break, except that a delimiter can
  close its own container and either side of a LayerPair/Slash boundary may touch.
  `(1,-3)/(0,2)/` works. `R(U)`, `R/`, and `R//note` do not.
- `//` takes precedence over `/`; adjacent slashes without spaces are comments, not two slices.
  A comment consumes all characters until CR/LF/EOF and owns one terminator if present.
  An additional newline is represented separately. Comments may contain notation delimiters.
- After `(`, look ahead for optional horizontal space, a signed digit sequence,
  optional horizontal space and comma. If present, parse a LayerPair; otherwise parse a Grouping.
  A pair permits horizontal spaces around comma and fields, no newlines within it.
  Once recognized, malformed pairs are errors, not a fallback grouping.
- Turn suffixes: a numeric magnitude followed by a single sign is a DialTurn; a bare family
  followed by two identical signs is a DoubleSignTurn. They cannot have layer prefixes or primes.
  A conventional move has optional layer prefix, unsigned magnitude and optional prime.
  Prime may be ASCII apostrophe, U+2019 or U+2032. A leading negative amount is only allowed
  in a layer pair. The default conventional/group/bracket amount is 1.
- All written numbers are decimal ASCII, with no leading zero unless exactly zero.
  Layer prefixes are positive; in ranges outer < inner. No puzzle size/order is inferred.
- Brackets have two nonempty *node sequences*: annotations count as nodes; an empty operand is
  rejected, but `[(), U]` is valid and expands to `U U'`. Empty top-level algorithms and groups
  are valid. Brackets and groupings accept repetition suffixes. Layer pairs do not: use
  `((1,-3))2` to repeat a pair. A slash similarly cannot have an amount.
- NISS, block comments, puzzle-specific notation profiles, and bare signed conventional suffixes
  are not supplied. An unsupported token must not be silently discarded.

## 2. Portable AST data shapes

An Algorithm is an ordered immutable sequence, represented in fixtures as
`{"nodes": [...]}`. Every node is a tagged record; field names are snake_case. Fields
listed below are required in the illustrative interchange representation.

| type | fields | meaning |
|---|---|---|
| move | family: string, amount: integer, inner_layer: integer/null, outer_layer: integer/null | conventional symbolic turn |
| layer_pair | top: integer, bottom: integer | atomic two-layer action; no split/reordering |
| slice | none | slash half-turn symbol |
| dial_turn | family: string, amount: integer | signed numeric dial action |
| double_sign_turn | family: string, direction: -1 or 1 | double-sign action |
| grouping | algorithm: Algorithm, amount: integer | repeat/invert body |
| commutator | a: Algorithm, b: Algorithm, amount: integer | repeated commutator |
| conjugate | a: Algorithm, b: Algorithm, amount: integer | repeated conjugate |
| pause | none | non-executable annotation |
| newline | none | logical line boundary |
| line_comment | text: string | verbatim payload after //; owns line terminator |

Null layer fields are explicit in fixtures. No metadata, source spans, computed fields or
language-specific class identities appear in the portable records. This is a fixture shape,
not a commitment to a public JSON encode/decode API. Python tests independently project the
AST into these records. Future languages must compare by tag/fields/ordering, not object identity.

## 3. Semantics

Let E(A) denote the ordered sequence of executable leaves from A, I denote symbolic inverse,
and concatenation denote ordered execution.

| node | symbolic inverse | expansion before repetition |
|---|---|---|
| Move | negate amount only | itself, including zero amount |
| LayerPair | negate both fields | itself atomically |
| Slash | itself (slash denotes a half-turn) | itself |
| DialTurn | negate amount | itself; zero canonicalizes positive |
| DoubleSignTurn | flip direction | itself |
| Grouping(A, n) | Grouping(A, -n) | E(A) |
| Commutator(A, B, n) | Commutator(B, A, n) | E(A) E(B) E(I(A)) E(I(B)) |
| Conjugate(A, B, n) | Conjugate(A, I(B), n) | E(A) E(B) E(I(A)) |
| Pause/Newline/LineComment | unchanged node | empty |

An Algorithm inverse reverses immediate node order and inverts each node. Repeating a
container with amount n uses the corresponding base sequence n times for n > 0;
zero emits nothing; negative repeats the reversed, individually inverted sequence |n| times.
Conventional action amounts are not expanded into unit moves: `R2` is one action (not two R).
There is no assumed order/modular arithmetic (including R2 inversion to R2').

All intermediate inverse/cancellation words are kept. For example, `[(), U]` emits U U',
and a conjugate with an annotation-only B still emits A and inverse A. No simplification
is performed, because deleting intermediate actions can change legality. Slash and paired
negation follow their explicit notation, not a generic assumption about a puzzle's period.
Clock historical standalone pin labels parse as Move; a puzzle resolver must decide whether
a particular symbol is reversible or suitable for structural inversion.

Structural equality compares records, including annotations and nested containers. Expanded
action equality compares ordered, exactly matching action leaves and ignores annotations.
Puzzle transformation equality is outside this subsystem; even R R' and an empty algorithm
are not expanded-action-equal. A zero-amount action remains in the stream for resolver policy.

## 4. Formatting and operations

Canonical formatting:
- Separate ordinary adjacent nodes by one space; no horizontal space at start of line or
  before newline; LF for line breaks. A comment emits // + exact payload + LF, even at EOF.
- Conventional layer range uses outer-inner prefix; default amount 1 omitted; -1 uses prime;
  negative magnitude uses unsigned digits + ASCII prime; zero emits 0 (no negative zero).
- Pair uses "(top, bottom)" with decimal signed integers. Slash is "/" with spaces between
  adjacent ordinary actions in canonical output. Dial uses decimal magnitude plus sign;
  double sign uses ++ or --. No alias rewriting.
- Grouping retains parentheses even if it contains a single bracket. Bracket nodes retain
  their own amount, using ", " or ": " between operands. This distinguishes `([R, U])2`
  from `[R, U]2` structurally. Explicit default amounts and source whitespace are not retained.

Within parser resource limits, parsing canonical output reproduces the same structure,
not necessarily the original text. Exact source preservation and per-node source spans remain
separate future editor concerns. Inversion reverses trivia as nodes (not comment attachment
to surrounding moves); formatting is safe because comments own their terminator.
Expansion returns an Algorithm containing executable actions only, not pauses/comments/newlines.
For playback that needs timing annotations, a separate expanded-leaf traversal may be needed.
Concatenation preserves immediate nodes. Repetition wraps one grouping even for 0 or 1.
Immediate iteration and length inspect immediate nodes only. No indexing/slicing API is
required because callers can use the immutable nodes tuple. No reverse multiplication yet.

## 5. Diagnostics and limits

Parse failures carry a stable candidate error code, message, zero-based offset, one-based
line and one-based column. Offset/column count Unicode code points, not UTF-8 bytes or UTF-16
code units; CRLF counts once as line ending, TAB counts as one code point (not display columns).
Use the original input for diagnostics. Exact message wording is not portable.
Error codes: unexpected_token, expected_delimiter, expected_separator, expected_integer,
empty_operand, missing_separator, invalid_integer, invalid_layer, invalid_suffix,
integer_limit, depth_limit, node_limit, source_limit. Parsing rejects the whole source; no
partial AST or recovery mode. Constructors reject invalid structural fields.

| Bound | Prototype policy |
|---|---|
| input source | at most 1,000,000 Unicode code points |
| AST nodes parsed | at most 100,000, excluding Algorithm wrapper records |
| nesting | 64 nested structural containers; paired actions are not containers |
| written integers | magnitude <= 2,147,483,647, symmetric range; layer indices >= 1 |
| eager expansion / action equality | default max_actions = 100,000; explicit None removes cap |
| lazy action stream | no default action-count cap; optional max_actions checked before first traversal |

Parser bounds are acceptance/resource policy, not puzzle limits. Programmatic Algorithm values
check depth and immediate node types but not source or total AST size; formatting a larger
programmatic or expanded AST may exceed parser limits. Action count is precomputed exactly
by each Algorithm from immediate child counts, independent of repetition magnitude; future
TS should use bigint (or explicitly documented checked arithmetic), Rust needs arbitrary
precision or a separately specified bounded counter. Values can exceed 64-bit counts.
Expansion budgets count emitted action tokens rather than moves of a puzzle's metric.
Action-empty subtrees are skipped without looping over their repetitions. Iterators are lazy
and single pass with depth-bounded traversal state; callers should take finite prefixes or
supply a budget for untrusted full traversal. Formatting, inversion and hashing depend on
structural size; no protection against exponentially shared programmatic DAGs or malicious
object mutation. Parser limits are fixed for review, not a hardened sandbox or configurable API.

## 6. Puzzle integration

The resolver owns family aliases, supported layers, move order, action interpretation,
state legality and metric counting. Static puzzles may recursively match Grouping/Commutator/
Conjugate and compose/invert/power transformations, using no eager expansion. Guarded puzzles
must check each action along a lazy sequence (including the full repeated path), not just
the final transformation. LayerPair is atomic at this boundary. Static optimization is
legal only when the puzzle's action semantics permit it. No puzzle runtime exists here.

Suggested shape (not an implemented API):
```python
from twisty.notation import Algorithm
from twisty.puzzle import Puzzle

alg = Algorithm.parse("[R, U]")
puzzle = Puzzle.from_builtin("3x3x3")
state = puzzle.apply(puzzle.initial_state, alg)
```

## 7. Conformance evidence

- fixtures/notation/valid.json: canonical text, inverse, expanded action text and count.
- invalid.json: candidate diagnostic code and source offset.
- ast.json: independently authored tagged AST shapes.
- External differential research compared against cubing.js, including intentional
  disagreements and counterexamples. Its runner and historical results are not shipped
  with the library.
- Python tests exercise constructor validity, bounded/lazy traversal, case sensitivity,
  whitespace/comment behavior and seeded recursive AST properties.

Changes to this draft should be reviewed before a public schema version is assigned.

### Review revision

Python `Slice` is renamed `Slash`; the draft fixture tag `slice` is unchanged to avoid
an unrelated wire-format change. Move layer arguments are keyword-only in Python.
`Structure` and `Annotation` are public union aliases. Comment ownership and action-only
expansion remain unchanged pending playback semantics review.
