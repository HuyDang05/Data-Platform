# L2-M01 DRAFT contracts

These JSON Schemas are design candidates. They are **DRAFT**, are not runtime-published and cannot
be used to mark CP-L2-01 or CP-L2-02 PASS.

| File | Owner / direction | Purpose |
| --- | --- | --- |
| `manifest-intake-receipt-v1.schema.json` | M01 → L1 delivery/operations | Deterministic accepted, duplicate or quarantined intake outcome |
| `processing-step-command-v1.schema.json` | M01 → M02…M08 | Versioned command with references/context only |
| `processing-step-status-v1.schema.json` | M02…M08 → M01 | Fenced progress/terminal status with artifact/evidence receipts |
| `workflow-control-command-v1.schema.json` | authorized control surface → M01 | Idempotent pause/resume/cancel/replay intent |
| `processing-run-status-v1.schema.json` | M01 → operations/L5 | Read-only safe run projection |
| `workflow-common-v1.schema.json` | M01 schema definitions | Shared M01 message definitions; not a generic Layer 2 business model |

`processing-step-command-v1` references the existing canonical L1 schemas by their `$id`; it does
not redefine `ConnectorReadReferenceV1` or `PublishedAssetV1`. Runtime models belong under
`data_platform.layer2_processing.m01_processing_workflow.public.v1`. Generation/drift verification must prove the
runtime schema and these reviewed candidates agree before maturity changes.

Compatibility policy:

- unknown fields are rejected;
- additive optional fields may be registered as a compatible minor only after producer/consumer
  fixture evidence;
- required-field, state/enum or semantic changes require a new major;
- unsupported majors are quarantined, not guessed or coerced;
- messages never contain raw documents, file bytes, extracted/normalized content, embeddings,
  secrets or credential material.

The examples are synthetic and non-sensitive. The M02 source-handoff example must be constructed in
tests from `tests/layer1_integration/fixtures/l1-manifest-published-producer-v1.json` so the same canonical
L1 fixture remains the source of truth rather than being copied here.
