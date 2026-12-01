# L3-M04 DRAFT contracts

These JSON Schemas define the Phase 1 public boundary. They are not active runtime claims.

| Schema | Producer → consumer | Purpose |
| --- | --- | --- |
| `manifest-intake-v1` | relay/reconciler/L5 → M04 | Normalize every trigger into one exact idempotent intake |
| `reference-validation-v1` | M04 → M01/M02/M03 composition | Prove exact tenant-bound source/evidence references |
| `materialization-receipt-v1` | M04 → L4/L5/store visibility | Immutable verified completion summary |
| `head-eligibility-v1` | M04 → L4/store readers | Resolve one completed current snapshot or explicit lag/revoke |
| `lineage-read-v1` | L4 → M04 | Bounded current/pinned provenance traversal with missing links |
| `status-resync-v1` | L5 gateway ↔ M04 | Safe status and authorized durable resync |

All schemas reject unknown fields. Examples intentionally contain only references/checksums/safe metadata.
Producer/consumer Pydantic DTOs and JSON Schema parity tests must be added before registry promotion.
