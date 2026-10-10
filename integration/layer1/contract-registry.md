# Layer 1 contract registry

All entries are **DRAFT** and **NOT_IMPLEMENTED**. None is BASELINE, PUBLISHED or available to
a runtime consumer.

| Contract | Owner | Intended consumers | Maturity |
| --- | --- | --- | --- |
| `SourceManifestV1` | L1-M03 | Layer 2 orchestrator; L5 projections | DRAFT |
| `ConnectorReadReferenceV1` | L1-M02 with L1-M01 lifecycle authority | Layer 2 readers | DRAFT |
| Management API v1 | L1-M01/L1-M03 by operation | L5-M01 gateway | DRAFT |
| Adapter descriptor | L1-M02 | L1-M01 registry; L1-M03 validation/discovery | DRAFT |
| `TechnicalDiscoveryAdapter` | L1-M03 application port | L1-M02 adapters | DRAFT |
| `RecordReaderAdapter` | L1-M02 | Layer 2 public reader SDK boundary | DRAFT |

Future module specs must define schema, version, errors, idempotency, owner/consumer tests,
security classification and compatibility before changing maturity.

