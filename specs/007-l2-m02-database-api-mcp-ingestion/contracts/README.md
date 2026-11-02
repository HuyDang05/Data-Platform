# L2-M02 DRAFT contracts

These schemas are Phase 1 design artifacts. They freeze the M02-owned public boundary before
implementation and do not promote CP-L2-01.

| Artifact | Owner | Consumer | Purpose |
| --- | --- | --- | --- |
| `raw-envelope-v1.schema.json` | L2-M02 | L2-M04 through M02 reader | Lossless typed BSON record plus provenance |
| `raw-envelope-batch-reference-v1.schema.json` | L2-M02 | M01/M04 | Reference-only committed batch identity |
| `raw-envelope-batch-read-request-v1.schema.json` | L2-M02 | L2-M04 | Tenant/binding-bound retrieval request |
| `raw-envelope-collection-reference-v1.schema.json` | L2-M02 | M01/M04 | Complete-only terminal ingestion root |
| `raw-envelope-collection-resolve-request-v1.schema.json` | L2-M02 | L2-M04 | Resolve a generic root artifact without exposing persistence |
| `raw-envelope-collection-page-request-v1.schema.json` | L2-M02 | L2-M04 | Bounded ordered-page traversal request |
| `raw-envelope-collection-page-v1.schema.json` | L2-M02 | L2-M04 | Cursor page of committed batch descriptors |
| `ingestion-checkpoint-v1.schema.json` | L2-M02 | M01 status/M02 recovery | Opaque immutable resume reference |
| `schema-drift-observation-v1.schema.json` | L2-M02 | Evidence/review consumers | Safe field/type drift metadata |

Examples under `examples/` MUST validate with JSON Schema Draft 2020-12 and format checking.
Runtime Pydantic contracts must generate equivalent required fields, enums and `extra=forbid`
behavior.

Compatibility rules:

- Strict version `1.0`; unknown fields and unsupported majors fail closed.
- Optional provenance/evidence additions require a registered additive minor and shared fixtures.
- Typed BSON tags, raw-value representation, canonicalization, record/batch identity, checksum
  material or checkpoint binding changes require a new major and migration/dual-reader decision.
- M01 messages carry batch/checkpoint/artifact references only. Raw envelopes are retrieved through
  `RawEnvelopeBatchReaderV1`, never embedded in an orchestration message.
- `RawEnvelopeBatchReferenceV1` remains one page. It is not reinterpreted as a collection.
  `RawEnvelopeCollectionReferenceV1` is the separate v1 terminal-root contract and remains DRAFT.
- Current Layer 1 offset/`default=str` structured batches are not sufficient producer fixtures;
  the L1 owner-contract convergence described in `research.md` blocks implementation.

