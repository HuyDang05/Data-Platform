# L4-M02 DRAFT V1 contracts

These schemas are design artifacts, not an activated runtime surface.

| File | Purpose |
| --- | --- |
| `planning-request-v1.schema.json` | Server-assembled input to M02 after M01 validation and M08 PRE |
| `planning-decision-v1.schema.json` | M02 plan or safe terminal non-plan decision |
| `examples/planned-exact-order-v1.json` | Exact-ID STRUCTURED plan |
| `examples/unsupported-order-mention-v1.json` | Honest missing `DocumentMention -> Order` decision |
| `examples/auto-lexical-only-v1.json` | Allowed AUTO lexical-only degradation obligation |

Contract rules:

- JSON Schema draft 2020-12, strict `additionalProperties: false`.
- Contract identity is `data-platform.l4.m02.<name>.v1`, schema version `1.0`.
- Unknown majors/fields fail closed.
- Examples use placeholders; checksums are syntactically valid and contain no production identifiers.
- These schemas do not activate L4-CP00/02/03/04. Activation requires reviewed Pydantic parity and
  producer/consumer evidence.

## Stable V1 reason codes

- `L4-M02-QUERY-AMBIGUOUS`
- `L4-M02-UNSUPPORTED-CAPABILITY`
- `L4-M02-UNSUPPORTED-RELATION-PATH`
- `L4-M02-PROFILE-MISMATCH`
- `L4-M02-FILTER-UNSUPPORTED`
- `L4-M02-POLICY-CONTEXT-UNUSABLE`
- `L4-M02-SNAPSHOT-UNUSABLE`
- `L4-M02-BUDGET-UNSATISFIABLE`
- `L4-M02-CONTRACT-UNSUPPORTED`
- `L4-M02-AUTO-DENSE-OMITTED` (warning obligation, not terminal reason)
