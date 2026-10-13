# Layer 1 contract registry

Wave S2 reviewed the L1-M01 entries on 2026-10-11. The L1-M02 business shapes were accepted as an
implementation baseline on 2026-10-12 using clarification choices A/A. `IMPLEMENTATION_BASELINE`
does not claim a deployed or published runtime. Operational provider contracts remain DRAFT.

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
| `AdapterDescriptorV1` (L1-C03) | L1-M02 | L1-M01 registry; L1-M03 validation/discovery | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| M01 `AdapterDescriptorReader` SELECT/EXACT port | L1-M01 | L1-M02 facade | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| `TechnicalValidationV1` (L1-C04) and normalized error | L1-M02 | L1-M03 | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| `TechnicalDiscoveryV1` (L1-C05 candidate) | L1-M03 | L1-M02 producer; L1-M03 consumer | DRAFT CONSUMER CANDIDATE |
| Provider cursor / compatibility report v1 | L1-M02 | L1-M03; release tooling | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| Public connector SDK v1 (L1-C10) | L1-M02 | Layer 2 | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |

The reviewed L1-M01 baseline fixes strict schema version `1.0`, `/api/v1`, safe Problem Details,
and Disable `202/PENDING`. M01 commits lifecycle, audit and durable revoke intent only; it never
claims the M03-owned reference has been revoked until a correlated outcome is consumed.

The L1-M02 baseline covers strict DTOs, immutable descriptor selection, exact-pin resolution,
compatibility, normalized technical facts, cursor binding, discovery metadata, and reader state.
It does not approve provider SDKs, network/environment behavior, secrets/TLS/egress, retry
execution, performance, migrations, global bootstrap, or production activation. L1-C05 remains
M03-owned and DRAFT until that consumer accepts it; L1-CP02 remains DRAFT.


