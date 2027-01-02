# Provisional declarative conformance

All data is synthetic and source-independent; no upstream tables. UTF-8 JSON.
Read [the draft format](../../declarative.md).

- `valid.json`: each case has a complete definition and algorithm outcomes.
  State rows give exact labeled final coordinates; order means transformation
  order; blocked is a mechanical rejection. Atomic pair and guard execution
  counts are explicit where relevant. The definitions are already in canonical
  data order for deterministic serialization checks.
- `invalid.json`: complete decoded-object cases with expected error category,
  path and optional limits. Use the construction boundary, not the raw JSON
  decoder. Defaults apply to unlisted limits.
- `invalid_json.json`: source strings intentionally contain invalid JSON or
  forbidden numeric tokens; feed the untouched source to the JSON boundary.
  Do not first decode and re-encode it (duplicate keys and decimals can be lost).
- `compatibility.json`: resolve base by the valid fixture name, replace the
  two identifiers, and check domain compatibility despite matching dimensions.

Fixtures are language-independent JSON records, not Python runtime objects.
Error precedence is fail-fast; these isolated cases establish the indicated
categories and locations, not a catch-all ordering across multiple failures.
