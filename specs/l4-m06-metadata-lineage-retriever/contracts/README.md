# L4-M06 contract package

These Draft 2020-12 schemas define the public boundary owned by L4-M06. They are design artifacts, not evidence that the current L3-M04 producers can serve them. The M06 composition root remains disabled until the capability proofs and real-store unlock tests in `producer-dependencies.md` pass.

The strict Python DRAFT mirror lives in `data_platform.layer4_access.m06_metadata_lineage_retriever.public.v1`. It is consumer-testable but remains non-published and capability-disabled; implementation presence does not promote producer maturity.

| Contract | Call position | Purpose |
|---|---|---|
| `snapshot-authority-request-v1.schema.json` | M01 pre-plan and response revalidation | Resolve CURRENT, verify an exact PINNED manifest, or revalidate a prior binding. |
| `snapshot-authority-result-v1.schema.json` | M06 -> M01 | Return a verified serving binding or a closed, content-free terminal status. |
| `metadata-lineage-execution-v1.schema.json` | M02 planned execution | Read authorized catalog metadata or trace a typed lineage reference within a verified binding. |
| `metadata-lineage-result-v1.schema.json` | M06 -> M02/M07 | Return filtered metadata or normalized evidence chains with claim-specific completeness. |

## Compatibility rules

- `schema_version` is exactly `1.0`; unknown fields and unknown enum values are rejected.
- A semantic change, field removal, or relaxed authorization invariant requires V2.
- Additive diagnostics may enter V1 only when optional and covered by old/new consumer tests.
- Requests carry the full authorized context and exact snapshot binding. An identifier alone is never authority.
- Producer statuses are normalized to the closed M06 vocabulary; producer exception text is never exposed.
- Cursor use is disabled until a producer proves a signed cursor binds principal, purpose, policy, selector, snapshot, filters and page budget.

## Examples

The `examples/` directory contains a CURRENT authority exchange, a complete PDF citation trace, a revoked revalidation, and a fail-before-read catalog filter rejection. CI must validate every example against the schema named by its `contract` field.
