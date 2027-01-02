# Runtime conformance examples (provisional)

These are authored synthetic arithmetic/partition examples, not puzzle catalog
data or serialized definitions. Expected coordinates were calculated manually
by adding signed phases and following the explicitly listed permutations.
The tests construct both definitions programmatically; no loader is implied.

## cases.json

Two named singleton orbits, top and bottom, orientation modulus 12. Start at
identity. Generator top adds 1 mod 12 in top; generator bottom adds 1 mod 12
in bottom. Both are explicitly unconditional. Dial key T1+ binds top and
double-sign B++ binds bottom. A layer pair selects (top, bottom) in that order.
Expected top and bottom are the resulting singleton phases.

## guarded_cases.json

Single orbit pieces, 4 slots, orientation modulus 2; start at identity.
R has destination-indexed permutation (3,0,1,2), delta (1,1,0,0), moving slots
{0,1,2,3}. U has permutation (0,2,1,3), delta (0,0,0,0), moving slots {1,2}.
Both use the attachment-partition rule; piece identities 0 and 1 are attached.
Each move key binds the like-named generator.

R shifts the attached pair into the U partition; U is initially blocked.
Accepted records specify exact resulting pieces, phases, expanded action count,
and executed primitive count. Blocked records specify the first failing
zero-based action and primitive indices. Failure returns no partial result.

Run `uv run --locked pytest src/twisty/puzzle/test_runtime.py`.
