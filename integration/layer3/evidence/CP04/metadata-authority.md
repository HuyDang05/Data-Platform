# CP04 — CP02 L3-M04 authority dependencies

Date 2026-11-20 · base `6f13afd6` · uncommitted working tree.

| Dependency | M02 port | Adapter (fail-closed) | Actual L3-M04 status |
| --- | --- | --- | --- |
| Exact route of a published `CHUNK_SETS`/`EMBEDDING_SETS` entry | `MaterializationRoute`, `VectorMaterializationTaskV1` | `VectorMaterializationDispatcher` (rejects non-M07 groups) | **absent** |
| Reference validation receipt | `ReferenceValidationPort` | `M04ReferenceValidation` (tenant/receipt binding, every reference resolved) | **absent** |
| Durable page checkpoint | `CheckpointPort` | `M04Checkpoint` (tenant/route binding, ack after local commit) | **absent** |
| Completed receipt | `CompletedReceiptPort` | `M04CompletedReceipts` (state must be `COMPLETED`, sha256 checksum, tenant) | **absent** |
| Current-head command | `VectorVisibilityCommandV1` | `ApplyVectorVisibility` (manifest verified, receipt confirmed, expected head + projection CAS) | **absent** |

Local verification uses an in-test stand-in (`tests/layer3/vector_index_support.py::FakeM04Client`),
which is explicitly not an L3-M04 implementation. With `enable_layer3_vector_runtime=true` and no
client, `Layer3Composition.vector_status` is `WAITING_FOR_L3_M04`.

**CP02: BLOCKED** — L3-M04 registry/checkpoint/receipt/head service is not implemented.
