# Layer 2 integration contract registry

This registry covers the L1→L2 bridge and Layer 2 foundation. It is not a ninth module or a
feature spec.

| Contract | Owner | Consumer | Maturity |
| --- | --- | --- | --- |
| `EventEnvelopeV1` / `layer1.source-manifest.published.v1` | L1-M03 | Future L2-M01 | BASELINE / LOCAL FIXTURE VERIFIED |
| `SourceManifestV1` | L1-M03 | Future L2-M01/M02/M03 | BASELINE / LOCAL FIXTURE VERIFIED |
| `ConnectorReadReferenceV1` | L1-M03 lifecycle; L1-M02 capability | Future L2 infrastructure adapters | BASELINE / LOCAL FIXTURE VERIFIED |
| `PublishedAssetV1` | L1-M03 | Future L2-M02/M03 | BASELINE / LOCAL FIXTURE VERIFIED |
| `AssetReadRequestV1` | L1-M02 | Future L2 infrastructure adapters | BASELINE / LOCAL FIXTURE VERIFIED |
| `StructuredBatchV1` | L1-M02 | Future L2-M02 | BASELINE / DETERMINISTIC PROVIDER FIXTURE |
| Drive descriptor/handle/chunk v1 | L1-M02 | Future L2-M03 | BASELINE / DETERMINISTIC PROVIDER FIXTURE |
| Layer 2 common/context/error/reference contracts v1 | Layer 2 foundation | L2-M01…M08 public boundaries | FOUNDATION / LOCAL VERIFIED |
| Stage/commit/`ArtifactReceiptV1` | Layer 2 boundary | `Layer3ArtifactPortV1` implementations | DEVELOPMENT BASELINE / LOCAL VERIFIED |
| `Layer3ArtifactPortV1` | Layer 2 boundary | L2 module application services | PORT BASELINE / NO PRODUCTION ADAPTER |
| `ManifestIntakeReceiptV1` | L2-M01 | L1 delivery/operations consumers | DRAFT / LOCAL CONTRACT VERIFIED |
| `ProcessingStepCommandV1` | L2-M01 | L2-M02…M08 protocol consumers | DRAFT / LOCAL PROTOCOL FIXTURE VERIFIED |
| `ProcessingStepStatusV1` | L2-M02…M08 | L2-M01 | DRAFT / LOCAL PROTOCOL FIXTURE VERIFIED |
| `WorkflowControlCommandV1` | authorized control surface | L2-M01 | DRAFT / LOCAL CONTRACT VERIFIED |
| `ProcessingRunStatusV1` | L2-M01 | operations/L5 consumers | DRAFT / LOCAL CONTRACT VERIFIED |

Layer 2 may import these only from `data_platform.layer1.contracts.v1`. The L5 handoff projection,
Layer 1 repositories/ORM/runtime and Layer 1 tables are not contracts. Live Atlas/Drive acceptance
is pending and is not implied by `BASELINE`.

`LocalArtifactSinkAdapter` is replaceable checkpoint infrastructure behind
`Layer3ArtifactPortV1`. It is forbidden in the production composition profile and is not a Layer 3
production implementation, catalog, search index or vector-store schema.
