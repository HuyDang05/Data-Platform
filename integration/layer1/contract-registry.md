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
| `ValidationResultV1` / `DiscoveryResultV1` | L1-M03 | L1-M01 projection; L5 management | DRAFT |
| `ObservedHealthV1` | L1-M03 | L1-M01 projection; L5 management | DRAFT |
| `M03PublicationFactV1` | L1-M03 | L1-M01 publication participant | DRAFT |
| `OperationalSourceConfigV1` | L1-M03 consumer contract; L1-M01 producer | L1-M03 synchronous workflow | DRAFT |
| `ReferenceRevokeOutcomeV2` | L1-M03 | L1-M01 projection; L5 | DRAFT (v1 remains readable) |
| M03 event envelope v1 (six event types) | L1-M03 | Layer 2; L5; audit consumers | DRAFT |
| `ProblemDetailsV2` | Layer 1 API contract owner | L5/API clients | DRAFT (v1 remains readable) |
| M03 management and Layer 2 control API v1 | L1-M03 by operation | L5; Layer 2 services | DRAFT |
| `AdapterDescriptorV1` (L1-C03) | L1-M02 | L1-M01 registry; L1-M03 validation/discovery | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| M01 `AdapterDescriptorReader` SELECT/EXACT port | L1-M01 | L1-M02 facade | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| `TechnicalValidationV1` (L1-C04) and normalized error | L1-M02 | L1-M03 | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| `TechnicalDiscoveryV1` (L1-C05 candidate) | L1-M03 | L1-M02 producer; L1-M03 consumer | DRAFT CONSUMER CANDIDATE |
| Provider cursor / compatibility report v1 | L1-M02 | L1-M03; release tooling | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| Public connector SDK v1 (L1-C10) | L1-M02 | Layer 2 | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| `ConnectorDefinitionV1` / `ConnectorCatalogV1` | L1-M02 | L1-M01 policy consumer; future L5-M01 | DRAFT / BUSINESS_LOGIC_ONLY |
| `ConnectorCapabilityDecisionV1` | L1-M02 | L1-M01; L1-M03 action guards; future L5-M01 | DRAFT / BUSINESS_LOGIC_ONLY |
| `AssetEligibilityDecisionV1` | L1-M03 | M03 publication; future L5 review projection | DRAFT / BUSINESS_LOGIC_ONLY |
| L5-M01 Management Gateway OpenAPI / Problem / Page / Command Context v1 | L5-M01 | L5-M02 generated browser client | DRAFT / OPERATIONAL_COMPOSITION |
| Provider-aware candidate/review/manifest/handoff projection v1 | L1-M03 | L5-M01; Layer 2 ingestion | RELEASE_CANDIDATE / LIVE_ACCEPTANCE_PENDING |
| Provider-aware candidate/review/manifest/handoff projection v1 | L1-M03 | L5-M01; Layer 2 ingestion | RELEASE_CANDIDATE / LIVE_ACCEPTANCE_PENDING |

The reviewed L1-M01 baseline fixes strict schema version `1.0`, `/api/v1`, safe Problem Details,
and Disable `202/PENDING`. M01 commits lifecycle, audit and durable revoke intent only; it never
claims the M03-owned reference has been revoked until a correlated outcome is consumed.

The L1-M02 baseline covers strict DTOs, immutable descriptor selection, exact-pin resolution,
compatibility, normalized technical facts, cursor binding, discovery metadata, and reader state.
It does not approve provider SDKs, network/environment behavior, secrets/TLS/egress, retry
execution, performance, migrations, global bootstrap, or production activation. L1-C05 remains
M03-owned and DRAFT until that consumer accepts it; L1-CP02 remains DRAFT.

The L1-M03 candidate set converges L1-C05 on the M03-owned
`TechnicalDiscoveryPageV1`; M02 is the producer and re-exports that public contract rather than
maintaining a duplicate DTO. Atomic publication is coordinated by M03 from serialized
`M03PublicationFactV1` facts, while the M01 participant writes only M01-owned state in the shared
transaction. `ReferenceRevokeOutcomeV2` and `ProblemDetailsV2` are explicit major migrations;
v1 history remains readable. These decisions do not change L1-CP03 status or authorize global
activation.

The PostgreSQL `SourceConfigVersionV1` TLS vocabulary now includes the additive `REQUIRE` value
used by the Supabase pooler. Existing `VERIFY_FULL`, `VERIFY_CA`, and `DISABLED_LOCAL_ONLY`
representations remain readable; the demo creates a new immutable config version instead of
rewriting historical configuration.

The 2026-10-15 catalog delta adds new v1 contracts rather than changing the meaning of adapter
descriptor v1 or source/config v1. The six legacy source-type values remain readable through a
read-only mapping; they do not authorize actions. Catalog runtime status is independent of adapter
binding, and all 15 definitions remain non-AVAILABLE until separate provider conformance evidence.

The 2026-10-16 Wave B delta adds DynamoDB, Cassandra and SharePoint configuration examples without
creating provider-specific modules or changing existing contract meaning. All six thesis-core
connectors remain `BETA`/VIEW-only. Local adapter conformance is not live-provider evidence and does
not authorize CP03-v2 or production cutover.

The 2026-10-24 release-candidate delta composes durable provider-aware candidates, per-asset review,
manifest publication and expiring Layer 2 read references through the L5 management gateway. It is
additive to the v1 contracts and does not change the meaning of `ELIGIBLE`: the asset is eligible for
Layer 2 handoff, not content-validated. Contract/API drift and automated browser gates pass, but
maturity remains `LIVE_ACCEPTANCE_PENDING` until owner-run Atlas and Drive evidence is approved.

The 2026-10-24 release-candidate delta composes durable provider-aware candidates, per-asset review,
manifest publication and expiring Layer 2 read references through the L5 management gateway. It is
additive to the v1 contracts and does not change the meaning of `ELIGIBLE`: the asset is eligible for
Layer 2 handoff, not content-validated. Contract/API drift and automated browser gates pass, but
maturity remains `LIVE_ACCEPTANCE_PENDING` until owner-run Atlas and Drive evidence is approved.

