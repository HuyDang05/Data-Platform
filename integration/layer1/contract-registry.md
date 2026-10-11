# Layer 1 contract registry

Wave S2 reviewed the L1-M01 entries on 2026-10-11. `IMPLEMENTATION_BASELINE` means the schema is
approved for M01 implementation and CP00/CP01 verification; it does not claim a deployed or
published runtime. Unrelated Layer 1 contracts remain DRAFT and NOT_IMPLEMENTED.

| Contract | Owner | Intended consumers | Maturity |
| --- | --- | --- | --- |
| `SourceManifestV1` | L1-M03 | Layer 2 orchestrator; L5 projections | DRAFT |
| `ConnectorReadReferenceV1` | L1-M03 lifecycle; L1-M02 reader capability; L1-M01 revoke authority through intent | Layer 2 readers | REVIEWED_DEPENDENCY |
| `SourceRegistrationV1` (L1-C01) | L1-M01 | L1-M02, L1-M03, L5 | IMPLEMENTATION_BASELINE |
| `SourceConfigVersionV1` (L1-C02) | L1-M01 | L1-M02, L1-M03 | IMPLEMENTATION_BASELINE |
| Management API v1 | L1-M01 by operation | L5-M01 gateway | IMPLEMENTATION_BASELINE |
| `SourceLifecycleEventV1` / `ReferenceRevokeRequestedV1` | L1-M01 | L1-M03, audit consumers | IMPLEMENTATION_BASELINE |
| `ReferenceRevokeOutcomeV1` | L1-M03 | L1-M01 projection | REVIEWED_DEPENDENCY |
| `ProblemDetailsV1` (L1-C09) | Layer 1 API contract owner | L5/API clients | IMPLEMENTATION_BASELINE |
| Validation/discovery publish facts | L1-M03 | L1-M01 | REVIEWED_DEPENDENCY |
| Adapter descriptor | L1-M02 | L1-M01 registry; L1-M03 validation/discovery | DRAFT |
| `TechnicalDiscoveryAdapter` | L1-M03 application port | L1-M02 adapters | DRAFT |
| `RecordReaderAdapter` | L1-M02 | Layer 2 public reader SDK boundary | DRAFT |

The reviewed L1-M01 baseline fixes strict schema version `1.0`, `/api/v1`, safe Problem Details,
and Disable `202/PENDING`. M01 commits lifecycle, audit and durable revoke intent only; it never
claims the M03-owned reference has been revoked until a correlated outcome is consumed.

