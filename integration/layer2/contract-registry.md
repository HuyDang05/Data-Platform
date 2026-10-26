# Layer 2 integration contract registry

This registry covers the pre-M01 L1→L2 bridge only. It is not a ninth module or a feature spec.

| Contract | Owner | Consumer | Maturity |
| --- | --- | --- | --- |
| `EventEnvelopeV1` / `layer1.source-manifest.published.v1` | L1-M03 | Future L2-M01 | BASELINE / LOCAL FIXTURE VERIFIED |
| `SourceManifestV1` | L1-M03 | Future L2-M01/M02/M03 | BASELINE / LOCAL FIXTURE VERIFIED |
| `ConnectorReadReferenceV1` | L1-M03 lifecycle; L1-M02 capability | Future L2 infrastructure adapters | BASELINE / LOCAL FIXTURE VERIFIED |
| `PublishedAssetV1` | L1-M03 | Future L2-M02/M03 | BASELINE / LOCAL FIXTURE VERIFIED |
| `AssetReadRequestV1` | L1-M02 | Future L2 infrastructure adapters | BASELINE / LOCAL FIXTURE VERIFIED |
| `StructuredBatchV1` | L1-M02 | Future L2-M02 | BASELINE / DETERMINISTIC PROVIDER FIXTURE |
| Drive descriptor/handle/chunk v1 | L1-M02 | Future L2-M03 | BASELINE / DETERMINISTIC PROVIDER FIXTURE |

Layer 2 may import these only from `data_platform.layer1.contracts.v1`. The L5 handoff projection,
Layer 1 repositories/ORM/runtime and Layer 1 tables are not contracts. Live Atlas/Drive acceptance
is pending and is not implied by `BASELINE`.
