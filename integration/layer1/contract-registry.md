# Layer 1 contract registry

Wave S2 reviewed the L1-M01 entries on 2026-10-11. The L1-M02 business shapes were accepted as an
implementation baseline on 2026-10-12 using clarification choices A/A. `IMPLEMENTATION_BASELINE`
does not claim a deployed or published runtime. Operational provider contracts remain DRAFT.

| Contract | Owner | Intended consumers | Maturity |
| --- | --- | --- | --- |
| `SourceManifestV1` | L1-M03 | Layer 2 contract consumers; L5 projection adapter | IMPLEMENTATION_BASELINE / LOCAL_FIXTURE_VERIFIED |
| `ConnectorReadReferenceV1` | L1-M03 lifecycle; L1-M02 reader capability; L1-M01 revoke authority through intent | Layer 2 readers | IMPLEMENTATION_BASELINE / LOCAL_FIXTURE_VERIFIED |
| `EventEnvelopeV1` + `layer1.source-manifest.published.v1` | L1-M03 | Layer 2 contract consumers | IMPLEMENTATION_BASELINE / LOCAL_FIXTURE_VERIFIED |
| `ManifestPublishedPayloadV1` + `PublishedAssetV1` | L1-M03 | Layer 2 contract consumers; L1-M02 readers | IMPLEMENTATION_BASELINE / LOCAL_FIXTURE_VERIFIED |
| Asset-read boundary v1 | L1-M02 | Layer 2 ingestion/extraction adapters | IMPLEMENTATION_BASELINE / DETERMINISTIC_PROVIDER_FIXTURE |
| MongoDB structured asset-read boundary v2 | L1-M02 | L2-M02 infrastructure adapter | IMPLEMENTATION_BASELINE / LOCAL PRODUCER-CONSUMER VERIFIED / LIVE ATLAS PENDING |
| MongoDB structured asset-read boundary v2 | L1-M02 | L2-M02 infrastructure adapter | IMPLEMENTATION_BASELINE / LOCAL PRODUCER-CONSUMER VERIFIED / LIVE ATLAS PENDING |
| MongoDB structured asset-read boundary v2 | L1-M02 | L2-M02 infrastructure adapter | IMPLEMENTATION_BASELINE / LOCAL PRODUCER-CONSUMER VERIFIED / LIVE ATLAS PENDING |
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
| Other M03 event envelope v1 event types | L1-M03 | L5; audit consumers | DRAFT |
| `ProblemDetailsV2` | Layer 1 API contract owner | L5/API clients | DRAFT (v1 remains readable) |
| M03 management and Layer 2 control API v1 | L1-M03 by operation | L5; Layer 2 services | DRAFT |
| `AdapterDescriptorV1` (L1-C03) | L1-M02 | L1-M01 registry; L1-M03 validation/discovery | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| M01 `AdapterDescriptorReader` SELECT/EXACT port | L1-M01 | L1-M02 facade | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| `TechnicalValidationV1` (L1-C04) and normalized error | L1-M02 | L1-M03 | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| `TechnicalDiscoveryV1` (L1-C05 candidate) | L1-M03 | L1-M02 producer; L1-M03 consumer | DRAFT CONSUMER CANDIDATE |
| Provider cursor / compatibility report v1 | L1-M02 | L1-M03; release tooling | IMPLEMENTATION_BASELINE / BUSINESS_LOGIC_ONLY |
| Legacy generic public connector SDK v1 (L1-C10) | L1-M02 | Compatibility callers | DEPRECATED FOR L1→L2 CONTENT READ; use asset-read boundary v1 |
| `ConnectorDefinitionV1` / `ConnectorCatalogV1` | L1-M02 | L1-M01 policy consumer; future L5-M01 | DRAFT / BUSINESS_LOGIC_ONLY |
| `ConnectorCapabilityDecisionV1` | L1-M02 | L1-M01; L1-M03 action guards; future L5-M01 | DRAFT / BUSINESS_LOGIC_ONLY |
| `AssetEligibilityDecisionV1` | L1-M03 | M03 publication; future L5 review projection | DRAFT / BUSINESS_LOGIC_ONLY |
| L5-M01 Management Gateway OpenAPI / Problem / Page / Command Context v1 | L5-M01 | L5-M02 generated browser client | DRAFT / OPERATIONAL_COMPOSITION |
| Provider-aware candidate/review/manifest/handoff projection v1 | L1-M03 | L5-M01 UI only | RELEASE_CANDIDATE / LIVE_ACCEPTANCE_PENDING / NOT AN INTEGRATION CONTRACT |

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

## 2026-10-26 L1→L2 bridge convergence

ADR-L1-L2-001 removes the unregistered legacy producer name. Active publication now serializes
`EventEnvelopeV1` with canonical manifest/reference contracts and reviewed published assets.
`M03EventEnvelopeV1` is a deprecated alias to the same class, not a second representation. The L5
handoff remains explicitly non-contract.

`READ_PUBLISHED_ASSET` is required for content reads. MongoDB returns structured batches and Drive
returns a verified immutable descriptor plus ranged byte chunks. Both adapters resolve credentials
internally and fail closed on binding/state/kind errors. Local tests are complete; live acceptance
remains pending and no Layer 1 checkpoint is promoted.

The 2026-10-27 MongoDB convergence adds the owner-versioned structured-reader v2 without changing
the Drive/file v1 boundary. V2 uses simple-collation `_id` keyset traversal, raw BSON records,
count/byte bounds, provider observations and a cursor bound to source, manifest, asset, adapter and
policy. The v1 offset-shaped structured batch remains readable for compatibility but is deprecated
for new M02 ingestion. Current authorization is re-evaluated through the Layer 1-owned resolver on
each enabled runtime read. This is local producer/consumer evidence only; Atlas acceptance remains
pending.

The 2026-10-27 MongoDB convergence adds the owner-versioned structured-reader v2 without changing
the Drive/file v1 boundary. V2 uses simple-collation `_id` keyset traversal, raw BSON records,
count/byte bounds, provider observations and a cursor bound to source, manifest, asset, adapter and
policy. The v1 offset-shaped structured batch remains readable for compatibility but is deprecated
for new M02 ingestion. Current authorization is re-evaluated through the Layer 1-owned resolver on
each enabled runtime read. This is local producer/consumer evidence only; Atlas acceptance remains
pending.

The 2026-10-27 MongoDB convergence adds the owner-versioned structured-reader v2 without changing
the Drive/file v1 boundary. V2 uses simple-collation `_id` keyset traversal, raw BSON records,
count/byte bounds, provider observations and a cursor bound to source, manifest, asset, adapter and
policy. The v1 offset-shaped structured batch remains readable for compatibility but is deprecated
for new M02 ingestion. Current authorization is re-evaluated through the Layer 1-owned resolver on
each enabled runtime read. This is local producer/consumer evidence only; Atlas acceptance remains
pending.

