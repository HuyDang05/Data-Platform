# Module Specification: L1-M02 — Connector & Protocol Adapters

**Status**: DRAFT — clarification complete; Wave S2 contract convergence required  
**Owner**: Layer 1 / L1-M02  
**Boundary**: Layer 1 — Connector & Protocol Adapters  
**Date**: 2026-10-15
**Method**: Module-first, contract-first, incremental integration through end-to-end checkpoints

## 1. Module Identity

- **Module ID**: `L1-M02`
- **English name**: Connector & Protocol Adapters
- **Vietnamese name**: Bộ kết nối và bộ chuyển đổi giao thức
- **Canonical directory**: `specs/002-l1-m02-connector-adapters/`
- **Specification unit**: exactly one architecture module.
- PostgreSQL, MongoDB, S3-compatible, Google Drive, REST/OpenAPI, MCP, the adapter registry, the public connector SDK, and L1-CP02 are capability increments or integration gates inside this module; none receives a separate specification.
- This specification defines observable behavior, ownership, invariants, contract candidates, and future evidence. It does not select provider SDKs, create final schemas, claim implementation, promote a contract to BASELINE, or mark L1-CP02 as passed.

### 1.1 Governing catalog delta — 2026-10-15

This delta supersedes the older six-`SourceType` product-scope interpretation while preserving its
historical readability. L1-M02 now owns two deliberately separate concepts:

1. **Connector Definition Catalog** — exactly 15 visible product definitions.
2. **Executable Adapter Binding Registry** — only reviewed, real runtime bindings.

The catalog has exactly six `THESIS_CORE` definitions (`mongodb`, `dynamodb`, `cassandra`,
`s3-compatible`, `google-drive`, `sharepoint`) and nine `CATALOG_ONLY` definitions (`postgresql`,
`mysql`, `snowflake`, `bigquery`, `kafka`, `salesforce`, `rest-api`, `tableau`, `power-bi`). Only
`NOSQL` and `UNSTRUCTURED_FILE` are accepted thesis data kinds. Catalog visibility never implies
runtime availability, and an adapter binding never promotes a definition to `AVAILABLE`.

The legacy values `POSTGRESQL`, `MONGODB`, `S3_COMPATIBLE`, `GOOGLE_DRIVE`, `REST_OPENAPI` and
`MCP_SERVER` remain readable through an explicit compatibility mapping. `MCP_SERVER` is historical
and hidden rather than a sixteenth connector. No historical row or contract is rewritten in place.

### 1.2 Catalog user scenarios

- **CAT-US1**: A management consumer lists the catalog and observes exactly 15 stable definitions,
  six thesis-core and nine catalog-only, from one backend-owned source of truth.
- **CAT-US2**: A source-management consumer asks whether an action is allowed and receives the
  server-computed action set plus a stable denial code/reason.
- **CAT-US3**: A direct caller attempts create, validate, discover or publish for catalog-only,
  unavailable, unbound or wrong-data-kind definitions and is rejected before provider I/O.
- **CAT-US4**: An auditor reads legacy source/config history using the compatibility mapping without
  gaining permission to create a new source from a historical type.
- **CAT-US5**: M03 classifies assets as `ELIGIBLE`, `NEEDS_REVIEW` or `OUT_OF_SCOPE` and refuses to
  publish a manifest containing anything other than eligible or authorized-review assets.

### 1.3 Catalog functional requirements

- **CAT-FR-001**: The system MUST expose exactly the 15 connector keys listed in §1.1, with stable
  English name, optional Vietnamese name, provider, project scope, runtime status, native category,
  native capabilities, accepted data kinds, adapter availability, config-schema version, safe icon
  reference, documentation summary, allowed actions and disabled reason.
- **CAT-FR-002**: `ConnectorDefinition`, executable adapter binding, project scope, runtime status,
  native category, native capability, accepted data kind, allowed action and asset eligibility MUST
  be distinct concepts; no single legacy enum may make a catalog-only connector createable.
- **CAT-FR-003**: Create, validate, discover and publish MUST be allowed only when the definition is
  `THESIS_CORE`, runtime status is `AVAILABLE`, a compatible executable binding exists and an
  accepted data kind is `NOSQL` or `UNSTRUCTURED_FILE`.
- **CAT-FR-004**: Catalog-only definitions MUST have no accepted thesis data kind and MUST be denied
  by the owning application/domain policy even when a caller forges a direct request.
- **CAT-FR-005**: Catalog definition presence MUST NOT create a binding; binding presence MUST NOT
  change runtime status. Status changes require separately recorded conformance evidence.
- **CAT-FR-006**: The operational PostgreSQL store MUST remain unaffected. The external PostgreSQL
  definition remains visible but cannot create sources or start/publish work; its existing demo
  adapter is reference/regression evidence only.
- **CAT-FR-007**: Public list/detail/action/config-schema/compatibility/problem contracts MUST be
  machine-verifiable. A breaking semantic change creates a new major version and retains a declared
  read/migration decision for the preceding version.
- **CAT-FR-008**: M01 MUST consume an M02-owned public policy port before registering a source,
  creating a config version or publishing a config, without importing M02 internals or persistence.
- **CAT-FR-009**: M03 MUST accept pipeline data kinds only from `NOSQL` and
  `UNSTRUCTURED_FILE`; asset eligibility is exactly `ELIGIBLE`, `NEEDS_REVIEW`, `OUT_OF_SCOPE`, and
  a non-publishable asset MUST block manifest publication.
- **CAT-FR-010**: Denials MUST use stable codes and safe explanations without credentials, provider
  responses, stack traces or internal implementation details.
- **CAT-FR-011**: The 15 definitions MUST be backend-owned and MUST NOT be duplicated as an
  authoritative list in frontend, demo or another Layer 1 module.
- **CAT-FR-012**: No definition may be reported `AVAILABLE` without executable conformance evidence;
  in this work package the safe initial state is that no connector is `AVAILABLE`.

### 1.4 Catalog success criteria

- **CAT-SC-001**: A catalog assertion returns exactly 15 unique keys, partitioned exactly 6/9.
- **CAT-SC-002**: Every forged create/validate/discover/publish attempt against all nine
  catalog-only definitions is rejected before provider invocation.
- **CAT-SC-003**: Every thesis-core definition lacking either `AVAILABLE` status or a compatible
  binding is rejected with a stable denial code and non-empty safe reason.
- **CAT-SC-004**: Existing v1 fixtures continue to deserialize and map deterministically; no
  historical record is rewritten or becomes executable through compatibility mapping.
- **CAT-SC-005**: Contract, unit, architecture and regression gates cover every CAT-FR requirement;
  no frontend, new provider network adapter or CP03 PASS claim is introduced.

### 1.5 Catalog edge cases and assumptions

- Duplicate keys, unknown enum values, catalog-only accepted kinds, `AVAILABLE` without evidence,
  or an action inconsistent with policy make the catalog invalid at construction time.
- An unknown legacy source type is readable only as an explicit unmapped historical value and is
  never eligible for a new action.
- File structure that metadata cannot establish safely defaults to `NEEDS_REVIEW`; only sufficient
  evidence or an authorized decision can make it `ELIGIBLE`.
- This work package creates no provider connection, frontend or global M03 worker activation.

## 2. Purpose and Business Goal

L1-M02 hides differences among six provider protocols behind versioned, provider-neutral connector contracts. It enables Layer 1 to validate connectivity and discover technical structure without reading business payload, while giving Layer 2 a separately exposed public reader capability that can read only under an immutable Connector Read Reference.

The business goal is to add or evolve a supported connector without changing M01 source/configuration ownership, M03 run/manifest/reference ownership, or Layer 2 ingestion orchestration. Every adapter must be selected deterministically, fail safely, protect secrets, obey common budgets, normalize errors, and produce repeatable evidence of conformance.

### Observable success outcomes

### 2026-10-16 Wave B operational delta

DynamoDB, Cassandra and SharePoint use the same provider-neutral validation/discovery result model
as Wave A. Their executable bindings are metadata-only and accept opaque credential references:

- DynamoDB exposes table, key schema, declared attributes, indexes and safe billing/capacity metadata
  through paginated `ListTables` and `DescribeTable`; it never calls item read/scan operations.
- Cassandra exposes keyspace, table, column/type, partition/clustering key, index and materialized-view
  facts from system schema metadata; it never selects application rows.
- SharePoint exposes site, drive/library, folder/file identity, MIME, size, version and modified time
  through Microsoft Graph metadata; it never downloads file content.

Local executable conformance permits `BETA` plus `VIEW` only. `AVAILABLE` and mutating actions require
credential security, live-provider conformance, full regression and E2E evidence.

- **SC-01**: Every immutable pinned config resolves to exactly one adapter key, version, checksum, and factory; no implicit version upgrade occurs.
- **SC-02**: All six baseline source types meet one conformance model for resolution, secret isolation, cancellation, cleanup, pagination, deterministic output, error normalization, and prohibited operations.
- **SC-03**: Provider audits for Layer 1 validation/discovery contain zero business-payload reads or side-effect operations.
- **SC-04**: A synthetic secret injected into a native failure appears zero times in DTOs, errors, logs, traces, metrics, audit, snapshots, and fingerprints.
- **SC-05**: Healthy validation completes at p95 ≤20 seconds and baseline technical discovery completes within 60 seconds at the volumes in §22.
- **SC-06**: Layer 2 consumes the public reader contract without importing Layer 1 repositories, ORM types, provider SDK types, or adapter-internal packages.
- **SC-07**: BR01–BR14, AC01–AC12, applicable NFRs, contract candidates, tests, and planned evidence are traceable without claiming evidence exists.

## 3. Current Repository Baseline

### 3.1 Confirmed baseline

- L1-M01 module-local business logic and its deterministic CP01 journey are verified. Real PostgreSQL migration/concurrency environment proof remains pending and must not be hidden by M02 work.
- L1-C01 `SourceRegistrationV1`, L1-C02 `SourceConfigVersionV1`, Management API v1, `SourceLifecycleEventV1`, `ReferenceRevokeRequestedV1`, and L1-C09 `ProblemDetailsV1` are `IMPLEMENTATION_BASELINE` for M01. M02 consumes them and does not redefine them.
- Public M01 schemas are strict, use `schema_version = 1.0`, and reject extra fields.
- M01 owns source identity, immutable configuration versions, source/config lifecycle, credential references, TLS profile references, and durable revoke intent. It does not resolve secrets or contact providers.
- M03 owns validation/discovery run state, observed health, manifests, publication, and Connector Read Reference lifecycle. M02 must not write M03 state.
- M01 remains disconnected from the global composition root. M02 specification and L1-CP02 use a deterministic test composition and must not activate production bootstrap.
- `src/data_platform/layer1/adapters/` contains only NOT_IMPLEMENTED ownership skeletons. No provider adapter or public reader SDK is implemented.
- L1-C03, L1-C04, L1-C05, and L1-C10 are not implementation baselines. Their ownership, shapes, examples, compatibility rules, and producer/consumer tests require Wave S2 convergence.

### 3.2 Repository observations

- M01 exposes `AdapterDescriptorReader.get_descriptor(source_type)` and `AdapterDescriptorFact(source_type,key,version,checksum,enabled)`. This cannot prove exact `adapter_pin.key/version/checksum` resolution and cannot fully represent ENABLED/DEPRECATED/DISABLED.
- L1-C02 and the M01 domain allow `adapter_pin = null`; all current valid L1-C02 examples omit it. The target requires every PUBLISHED config to carry an exact immutable pin.
- M01 publication obtains the descriptor by source type and checks only `enabled`; it does not compare the descriptor with the target config pin.
- `integration/layer1/traceability.md` remains DRAFT and says module identifiers do not exist. That is stale after M01 and this spec, but the file is not modified in this cycle.
- Several Layer 1/test/contracts README banners still describe the reset skeleton as NOT_IMPLEMENTED although M01 code/evidence exists. They are reconciliation items, not authority to weaken M02 boundaries.

## 4. Scope

### In scope

- Versioned adapter descriptors and deterministic registry for exactly six baseline source types.
- Exact adapter-pin/checksum resolution, status, and compatibility decisions.
- Provider-neutral technical validation and technical structure discovery.
- Runtime secret, TLS, egress, timeout, cancellation, resource, retry, cleanup, and normalized-error boundaries.
- Common adapter conformance requirements, fixtures, and expected evidence.
- Provider-specific technical metadata behavior for all six source types.
- A public versioned reader contract for Layer 2, separated from Layer 1 validation/discovery.
- Compatibility reporting across adapter/config/manifest/protocol/runtime versions.
- L1-CP02 preparation through approved public contracts and a deterministic harness.

### Capability increments within L1-M02

1. Descriptor, registry, and exact resolver.
2. Runtime security, errors, timeout, cancellation, retry, and cleanup.
3. PostgreSQL technical adapter.
4. MongoDB technical adapter.
5. S3-compatible and Google Drive technical adapters.
6. REST/OpenAPI and MCP technical adapters.
7. Public connector reader contract for Layer 2.
8. Six-source conformance and compatibility evidence.

## 5. Out of Scope

- M01 source/configuration/credential lifecycle or persistence.
- M03 runs, worker claims, health, manifests, fingerprints, change classification, publication, outbox, or reference lifecycle.
- Layer 2 ingestion loops/checkpoints/batches, raw envelopes, storage, parsing, OCR, sampling, profiling, classification, enrichment, or business semantics.
- UI, management projections, global bootstrap activation, migrations, provider SDK selection, or deployment.
- Any source type beyond POSTGRESQL, MONGODB, S3_COMPATIBLE, GOOGLE_DRIVE, REST_OPENAPI, and MCP_SERVER.
- Separate specs for provider adapters, registry, SDK, or L1-CP02.

## 6. Responsibility and Source of Truth

| Concern | Owner | L1-M02 responsibility | Prohibition |
| --- | --- | --- | --- |
| Source/config/lifecycle | M01 | Consume L1-C01/L1-C02 | No M01 repository/ORM/write |
| Descriptor/registry/version/checksum/status/capability | M02 | Own semantics and implementations | No duplicate SourceType |
| Technical validation | M02 semantics; M03 run state | Implement normalized behavior | No run-state transition |
| Technical discovery port | Proposed M03 consumer port; M02 implementation | Implement approved boundary | No M03 internal import; package ownership open in Wave S2 |
| Manifest/fingerprint/publication | M03 | Return technical DTO/cursor | No persistence/publication |
| Read Reference lifecycle | M03; M01 revoke intent | Own reader capability interpretation | No reference state write |
| Public reader SDK | Layer 1 public boundary; M02 capability | Supply Layer 2 surface | Layer 1 cannot call payload reads |
| Business ingestion/payload | Layer 2 | Enforce reference/config/scope | No Layer 1 ingestion/business processing |
| Secret material | External resolver | Accept operation-scoped SecretBundle | No direct Vault/DB access or serialization |

## 7. Actors and Consumers

| Actor / consumer | Allowed | Forbidden |
| --- | --- | --- |
| M01 | Query descriptor/status/compatibility via public contract | Import implementation; source-type-only lookup after exact pin exists |
| M03 | Invoke technical validation/discovery; decide retry/run state | Import provider SDK; accept provider-native objects |
| Layer 2 | Open/page reader under immutable reference | Import internals/ORM/repository; bypass reference policy |
| Secret resolver | Deliver operation-scoped secret/TLS material | Put material in serializable contract |
| Release operator | Register reviewed packages; observe sanitized evidence | Override checksum/status without contract behavior |
| Provider | Answer permitted technical metadata operations | Receive business-read or side-effect calls from Layer 1 |
| Security reviewer | Inspect sanitized audits/reports | Receive credentials/raw bodies/business records |

## 8. Domain Vocabulary

- **Adapter Descriptor**: immutable public identity, supported schemas/protocols/capabilities, runtime floor, status, and checksum.
- **Adapter Pin**: exact key, semantic version, and checksum bound to a config version.
- **Adapter Registry**: deterministic exact-pin-to-package/factory mapping; not a fourth module.
- **Technical Validation**: connection/auth/protocol/metadata-permission checks without business payload.
- **Technical Discovery**: read-only declared provider metadata enumeration without sampling.
- **TechnicalDiscoveryAdapter**: provider-neutral validation/discovery behavior used by M03.
- **RecordReaderAdapter**: public reader behavior exposed only to Layer 2 runtime.
- **SecretBundle**: non-serializable operation-scoped credential material.
- **ResolvedConnectionSpec**: sanitized runtime view of config, exact resolution, and policy.
- **Provider Cursor**: bounded provider continuation state in a versioned neutral envelope.
- **Normalized Adapter Error**: stable sanitized code/category/retryability for native failure.
- **Business payload**: row/document, object bytes/content, REST response data, MCP result, or derived sample/profile.
- **Technical metadata**: names/types/schemas/indexes/constraints/sizes/versions/checksums/capabilities allowed by §14.
- **Conformance fixture**: synthetic secret-free provider state and expected technical output/audit.
- **Grace period**: baseline 30-day period for an already-published reference pinned to a newly disabled adapter, governed by reviewed lifecycle contract.

## 9. Module Scenarios

| ID | Actor | Preconditions/input | Observable result | Failure behavior | Links | Planned evidence |
| --- | --- | --- | --- | --- | --- | --- |
| M02-MS01 | Operator/M01/M03 | Six reviewed descriptors | Unique registrations | Conflicting duplicate fails closed | BR01/14, AC12 | descriptor/registry matrix |
| M02-MS02 | M01/M03 | Exact pin | One matching package/factory | Missing/incompatible pin fails before secret/network | BR01/03, AC01 | resolution trace |
| M02-MS03 | M01/M03 | Unknown version or bad checksum | No adapter constructed | defined not-found/integrity error | BR03, AC01 | integrity tests |
| M02-MS04 | M01/M03 | DISABLED descriptor | New work rejected before secret | M03 still owns reference lifecycle | BR01, AC02 | no-call/status audit |
| M02-MS05 | M03 | Valid config/pin/secret/context | Sanitized validation evidence | Normalized error and cleanup | BR02/04/05/13, AC11 | conformance/scan |
| M02-MS06 | M03 | Auth/permission/protocol failure | Stable category/code/retryability | No native body/secret crosses boundary | BR13, AC10/11 | error snapshot |
| M02-MS07 | M03 | Multi-page catalog | Ordered deterministic pages/cursor | Partial failure returns safe cursor/error | BR05/14, AC04–08 | pagination/determinism |
| M02-MS08 | M03 | Cancellation during I/O | Stop; close within 2s | No retry/state write | BR05, AC09 | leak test |
| M02-MS09 | M03 | Transient then success | Bounded retry classification | Budget/cancellation caps attempts | BR06/13, AC10 | backoff trace |
| M02-MS10 | M03 | Config/auth/permission/TLS failure | One non-retryable result | No hidden SDK retry | BR06/13, AC10 | taxonomy test |
| M02-MS11 | M03 | PostgreSQL scope | Catalog only | No business relation query | BR07, AC03 | statement audit |
| M02-MS12 | M03 | MongoDB scope | Declared metadata | No document read/inference | BR08, AC04 | command audit |
| M02-MS13 | M03 | S3 scope | Listing metadata | No bytes/range read | BR09, AC05 | operation audit |
| M02-MS14 | M03 | Drive scope | Paginated metadata | No download/export/thumbnail | BR10, AC06 | request audit |
| M02-MS15 | M03 | OpenAPI reference | Operation/schema catalog | No business endpoint call | BR11, AC07 | access log |
| M02-MS16 | M03 | Pinned MCP revision | Capability/descriptors | No resource/tool/prompt execution | BR12, AC08 | method audit |
| M02-MS17 | Layer 2 | Active read reference | Reader pages within scope | Revoked/expired stops safely | BR02/14, AC12 | consumer test |
| M02-MS18 | Architecture test | Layer 1 graph | No reader payload method reachable | Import/call fails gate | BR02, AC03–08 | dependency report |
| M02-MS19 | Producer/consumers | v1.3 fixture vs v1.4 | Semantics preserved | Reject minor; require major/migration | BR14, AC12 | compatibility report |
| M02-MS20 | CP02 harness | Published PostgreSQL config | Pin→checksum→validate→discover→close | Any boundary failure fails CP02 | BR01–07/13/14 | CP02 bundle |

## 10. Input and Output Behavior

### Inputs

| Input | Required/nullability | Authority and rule |
| --- | --- | --- |
| SourceRegistrationV1 | Optional identity context | M01/L1-C01; never redefined |
| SourceConfigVersionV1 | Required for operations | M01/L1-C02; immutable |
| AdapterPin | Exact runtime pin required; request-layer omission is allowed only before pre-DRAFT selection | Key/version/checksum non-empty; every newly persisted DRAFT is pinned; mismatch fails closed |
| AdapterDescriptorV1 | Required after resolution | M02/L1-C03; exact match |
| ResolvedConnectionSpec | Required | Provider-neutral; no raw secret |
| SecretBundle | Required unless reviewed auth is NONE | In-memory, non-serializable, operation lifetime |
| RunContext/CancellationToken | Required | IDs/budgets/cancellation, not run-state authority |
| ProviderCursorV1 | Optional first page/non-pageable | Opaque, bounded, no secret/payload |
| ConnectorReadReferenceView | Required for reader | Active, unexpired, exact config/adapter/scope |

### Outputs

| Consumer | Output | Required behavior | Forbidden content |
| --- | --- | --- | --- |
| M01 | descriptor/status/version/checksum/compatibility/capabilities | exact and sanitized | factory/client/secret |
| M03 | validation result/evidence | neutral category/timing/capability evidence | native exception/body/payload |
| M03 | technical structure/cursor | deterministic, paged, versioned | SDK object/ORM/row/document/bytes |
| M03 | normalized error | stable code/category/retryability | query/header/body/credential |
| Layer 2 | reader/open/page result | immutable reference enforcement | internal service/ORM/policy bypass |

M02 never changes M01/M03 state when returning outputs. M03 owns run/manifest handling; Layer 2 owns ingestion/storage.

## 11. Adapter Descriptor and Registry Rules

Descriptors contain schema version, adapter key/version/source type, supported config/manifest/protocol versions, capabilities, minimum runtime version, status, and package checksum. Public serialization excludes factory handles, clients, secrets, endpoints, payload, and internal paths.

Baseline keys: `postgresql`, `mongodb`, `s3-compatible`, `google-drive`, `rest-openapi`, `mcp`. Status: `ENABLED`, `DEPRECATED`, `DISABLED`. Capabilities: `VALIDATE_CONNECTION`, `DISCOVER_STRUCTURE`, `READ_RECORDS`, `READ_OBJECT_BYTES`, `READ_API_OPERATION`, `READ_MCP_RESOURCE`, `CALL_MCP_TOOL`. Unknown v1 enum values fail validation.

Registry invariants:

1. `(source_type, major)` maps to a reviewed family; exact `(key,version,checksum)` maps to one package/factory.
2. Same key/version with different checksums fails closed.
3. Resolver uses source type plus exact pin; source type alone is insufficient for immutable/published config.
4. No automatic upgrade after pinning.
5. A create request may omit a pin only so M01 can invoke deterministic pre-DRAFT selection; the selected exact pin is persisted atomically with the new DRAFT, so no newly persisted DRAFT is unpinned.
6. DISABLED rejects new work before secret/network.
7. DEPRECATED resolves only under reviewed policy and emits a sanitized warning.
8. Published references follow the reviewed 30-day grace contract; M02 signals status, M03 owns lifecycle.
9. Runtime/schema/protocol incompatibility fails before provider operations when knowable.

## 12. Technical Discovery Contract

`TechnicalDiscoveryAdapter` behaves as `validate_config`, `validate_connection`, `discover_structure`, and `close`.

- `validate_config` is deterministic with no I/O/secret resolution.
- `validate_connection` verifies connectivity/auth/protocol/minimum metadata permission without payload.
- `discover_structure` reads only §14 metadata and returns neutral deterministic pages.
- Adapter receives reviewed resolved spec, secret, context, cancellation, optional cursor; it reads no M01/M03 repository.
- Cursor is a technical resume token, not a Layer 2 ingestion checkpoint or transfer of M03 run ownership.
- `close` is safe after partial initialization and repeated per final contract; cleanup covers success/failure/timeout/cancellation.
- M03 is proposed consumer-port owner and M02 implementation owner; final package/DTO ownership is Wave S2-blocking.

## 13. Public Reader Contract

`RecordReaderAdapter` behaves as `open_reader`, `read_page`, and `close` and is exposed only through L1-C10 to Layer 2.

- Open requires active, unexpired reference matching source/config/adapter/scope/capability.
- Page may return business payload only to Layer 2 runtime; Layer 1 validation/discovery cannot call it.
- Layer 2 owns ingestion loop/checkpoint/batch/retry/raw envelope and payload processing.
- Reader cannot broaden scope or substitute newer config/adapter/reference.
- Revoked/expired references stop at the reviewed safe page boundary; M02 does not update lifecycle.
- Public DTOs contain no provider client/session, internal repository/ORM, secret, or unreviewed native object.
- Architecture tests reject Layer 2 internal imports and Layer 1 payload-reader calls.

## 14. Six Source Type Requirements

| Source | Permitted validation/discovery | Prohibited in Layer 1 | Evidence |
| --- | --- | --- | --- |
| POSTGRESQL | TLS/auth/`SELECT 1`/metadata permission; database/schema/relation/column/type/null/default/constraints/index/comment | business SELECT/COUNT/sample/profile; raw identifier concatenation | statement audit |
| MONGODB | ping/hello/listCollections nameOnly; collection/view/options/validator/index | find/aggregate/sample/mapReduce/document/inference | command audit; UNAVAILABLE without validator |
| S3_COMPATIBLE | HeadBucket; ListObjectsV2 MaxKeys=1; paged key/size/ETag/version/time/class; policy-bound HeadObject ≤100 | GetObject/SelectObjectContent/range GET/bytes/text | S3/MinIO audit |
| GOOGLE_DRIVE | files.list pageSize=1 for validation; paged approved file/folder/shared-drive metadata | download/export/thumbnail/body/OCR | Drive request audit |
| REST_OPENAPI | DNS/TLS/auth metadata; approved OpenAPI; allowlisted GET/HEAD health with discarded body; parse technical schemas | business operation/sample/business response/disallowed external ref | upstream access log |
| MCP_SERVER | STREAMABLE_HTTP initialization/pinned revision; server/capabilities/resource/tool/prompt descriptors | resources/read, tools/call, prompts/get, payload | method audit |

Provider output is canonical for the same fixture, optional metadata is absent/null by final contract rather than inferred, and pagination prevents unbounded memory use.

## 15. Security and Secret Boundary

1. SecretResolver supplies SecretBundle; adapters never access Vault/credential DB.
2. Secrets are non-serializable and absent from repr, errors, DTOs, metrics, traces, audit, logs, snapshots, and fingerprints.
3. Secret references and clients/sessions/pools release on every terminal outcome, including cancellation/partial initialization.
4. Production requires VERIFY_FULL/VERIFY_CA; DISABLED_LOCAL_ONLY is local-test only.
5. CA/certificate/private key comes via tls_profile_ref, never config/telemetry material.
6. Egress allowlist applies before and immediately after DNS; loopback/link-local/metadata and rebinding fail closed outside local-test.
7. Redirects default off; reviewed exceptions are same-host HTTPS only.
8. OpenAPI references obey origin allowlist and recursion/decompression/payload limits.
9. Read-only credentials and audits prove zero provider write/delete/side effect.
10. Sanitization occurs before native error leaves the boundary; truncation alone is insufficient.

## 16. Timeout, Cancellation and Resource Budget

| Budget | Baseline |
| --- | --- |
| Connect/read timeout | 5s / 10s |
| Total validation attempt | 20s |
| Discovery run budget exposed to adapter | 300s |
| Connections per discovery run | ≤3 |
| HTTP concurrency | ≤5 |
| Metadata page | ≤1,000 items |
| Cleanup after cancellation | ≤2s |
| S3 HeadObject | ≤100 |

Adapters check cancellation before connect/retry/page continuation, stop background work after terminal result, close all resources, return RESOURCE_LIMIT on budget excess, and return a safe cursor only where reviewed. They do not raise budgets heuristically.

## 17. Retry Policy

M02 classifies; M03/application orchestrates. Hidden SDK retries that alter attempts, latency, audit, cancellation, or total budget are prohibited.

| Category | Retryable | Behavior |
| --- | --- | --- |
| TIMEOUT, transient NETWORK/reset, temporary DNS | Yes | ≤3 attempts within budget |
| RATE_LIMIT/429 | Yes | Safe provider delay if within budget, else common backoff |
| HTTP 5xx/provider transient | Yes | bounded retry |
| CONFIG/AUTHENTICATION/AUTHORIZATION | No | one attempt |
| TLS policy/cert/hostname | No | fail closed |
| UNSUPPORTED/deterministic protocol mismatch | No | compatibility decision |
| Cancellation | No | stop and clean up |
| Checksum/integrity | No | no secret/network |

Backoff is 0.5s, 1s, 2s with full jitter and total-budget cap. Attempts/classification are observable in sanitized evidence.

## 18. Normalized Error Behavior

Minimum categories: CONFIG, DNS, NETWORK, TIMEOUT, TLS, AUTHENTICATION, AUTHORIZATION, RATE_LIMIT, PROTOCOL, UNSUPPORTED, RESOURCE_LIMIT, INTERNAL.

Normalized errors contain schema version, error code, category, retryable, sanitized message, optional safe provider status, operation, attempt, and cause fingerprint. Final required/optional/nullability is Wave S2 work. Raw body/header/cookie/password/token/key/secret URI/credential DSN/business content is forbidden.

| Code | Trigger | Category | Retryable |
| --- | --- | --- | --- |
| L1-ADAPTER-NOT-FOUND | Exact supported adapter absent | CONFIG/UNSUPPORTED, final catalog decision | No |
| L1-ADAPTER-INTEGRITY-FAILED | checksum/conflicting registration | INTERNAL/UNSUPPORTED, final decision | No |
| L1-ADAPTER-DISABLED | new work targets disabled version | UNSUPPORTED | No |
| L1-PROTOCOL-VERSION-UNSUPPORTED | pinned revision unsupported | PROTOCOL/UNSUPPORTED | No |

Any additional public code requires trigger/category/retryability/safe mapping/examples and Wave S2 review; this spec does not change L1-C09.

## 19. Versioning and Compatibility

- Adapter versions use Semantic Versioning. Minor additions are optional and preserve existing meaning/unknown policy.
- Removal/rename/semantic change, broader provider operation, cursor meaning change, or optional→required is breaking: new major plus migration decision.
- Supported config/manifest/protocol versions are explicit; unsupported input fails rather than being reinterpreted.
- Exact pins are immutable and never follow `latest`.
- DEPRECATED remains compatible during reviewed transition; DISABLED blocks new work and signals lifecycle owner.
- Compatibility tests cover prior valid, boundary, invalid, unknown enum/field, and semantic preservation fixtures.

## 20. Business Requirements

- **L1-M02-BR01 — Deterministic adapter registry.** Map source type, exact adapter version, and checksum to one reviewed factory; represent ENABLED/DEPRECATED/DISABLED; reject conflicting registrations; block new work for DISABLED; expose the 30-day grace-policy signal without owning reference lifecycle.
- **L1-M02-BR02 — Public connector contracts.** Keep TechnicalDiscoveryAdapter and RecordReaderAdapter separate and provider-neutral. Public surfaces contain no provider SDK, internal web model, persistence session, repository, or ORM entity.
- **L1-M02-BR03 — Adapter selection.** Resolve from source_type plus exact adapter_pin; never mutate an immutable pin or auto-upgrade after pinning; return defined not-found/integrity failures before secret/network where possible.
- **L1-M02-BR04 — Runtime secret resolution.** Receive a non-serializable operation-scoped SecretBundle from a resolver; never access Vault directly; release secrets and close resources after every terminal outcome.
- **L1-M02-BR05 — Timeout and resource budget.** Enforce §16 budgets, pagination, cancellation, bounded memory, and reviewed resume-cursor behavior.
- **L1-M02-BR06 — Controlled retry.** Return stable classification/retryability while orchestration owns attempts; prohibit hidden retry; cap attempts/backoff by §17.
- **L1-M02-BR07 — PostgreSQL adapter.** Use only handshake, SELECT 1, and catalog/information-schema operations for validation/discovery; never read business relations.
- **L1-M02-BR08 — MongoDB adapter.** Use only ping, hello, listCollections, and declared validator/options/index metadata; never read/sample/infer documents.
- **L1-M02-BR09 — S3-compatible adapter.** Use HeadBucket, ListObjectsV2, and policy-bound HeadObject only; never retrieve object bytes.
- **L1-M02-BR10 — Google Drive adapter.** Use files.list and approved metadata only; never download, export, request thumbnail, or read content.
- **L1-M02-BR11 — REST/OpenAPI adapter.** Fetch/parse approved schemas and optional allowlisted health metadata; never invoke business operations or retain business responses.
- **L1-M02-BR12 — MCP adapter.** Perform pinned-revision protocol discovery and descriptor cataloging only; never call resources/read, tools/call, or prompts/get in Layer 1.
- **L1-M02-BR13 — Normalized errors.** Map native failure to stable code/category/retryability after sanitization and before leaving the boundary.
- **L1-M02-BR14 — Compatibility and contract test.** Every adapter supplies descriptor/config/scope metadata, synthetic fixture, and common conformance suite; minor changes preserve semantics and breaking changes require a major plus migration decision.

## 21. Acceptance Criteria

| ID | Given / When / Then | BR | Test level | Fixture/audit and evidence |
| --- | --- | --- | --- | --- |
| L1-M02-AC01 | **Given** POSTGRESQL config pinned to `postgresql@1.4.2` and checksum; **When** validation starts; **Then** exactly 1.4.2/checksum resolves, neither 1.5 nor 2.0 is selected, evidence records the pin, and source-type-only resolution is rejected. | BR01/03 | contract + integration | registry fixture; resolution trace |
| L1-M02-AC02 | **Given** pinned version is DISABLED; **When** new validation/discovery is requested; **Then** L1-ADAPTER-DISABLED returns before secret/network, existing references follow grace contract, and M02 changes no reference state. | BR01/03 | unit + CP02 failure | no-call/status audit |
| L1-M02-AC03 | **Given** PostgreSQL has `customers` and statement audit; **When** validation/discovery completes; **Then** audit contains handshake, SELECT 1, and catalog operations only, with no business relation read. | BR07 | adapter integration | statement audit |
| L1-M02-AC04 | **Given** MongoDB `orders` has no validator; **When** discovery runs; **Then** collection/index metadata and `field_schema_status=UNAVAILABLE` return, with no find/aggregate/sample. | BR08 | adapter integration | Mongo command audit |
| L1-M02-AC05 | **Given** S3 bucket has a PDF; **When** discovery runs; **Then** only HeadBucket/ListObjectsV2/policy-bound HeadObject occur, no GetObject/range read, and no bytes/text return. | BR09 | adapter integration | MinIO audit |
| L1-M02-AC06 | **Given** Drive folder has 30 PDFs; **When** validation/discovery runs; **Then** files.list paginates exact metadata and no media get/export/thumbnail/content request occurs. | BR10 | fake parity + smoke | Drive request audit |
| L1-M02-AC07 | **Given** OpenAPI describes POST `/orders` and GET `/customers`; **When** discovery runs; **Then** scoped descriptors appear but upstream has no calls to those paths and stores no business response. | BR11 | deterministic server | access log |
| L1-M02-AC08 | **Given** MCP declares a resource and side-effect tool; **When** discovery runs; **Then** descriptors appear and audit has no resources/read, tools/call, or prompts/get. | BR12 | deterministic server | method audit |
| L1-M02-AC09 | **Given** upstream exceeds read timeout; **When** cancelled; **Then** retry stops, resources close within 2s, no connection leaks, normalized cancellation returns, and M02 does not update M03 state. | BR04/05/06/13 | fault integration | leak/cancellation trace |
| L1-M02-AC10 | **Given** first attempt gets HTTP 503 and second succeeds; **When** policy runs; **Then** exactly two attempts obey backoff and succeed. **Given** HTTP 401; **Then** one AUTHENTICATION/non-retryable attempt occurs. | BR06/13 | unit + integration | attempt trace |
| L1-M02-AC11 | **Given** fixture secret occurs in native exception; **When** mapped; **Then** API/error/log/audit/trace/fingerprint contain no secret and scanning captured output finds zero occurrences. | BR04/13 | security | scan/snapshot |
| L1-M02-AC12 | **Given** adapter 1.3 config/manifest fixtures; **When** tested with 1.4; **Then** they deserialize and retain semantics with compatible optional additions; otherwise CI rejects minor and requires major plus migration decision. | BR14 | producer/consumer | compatibility report |

No acceptance criterion is claimed as passed by this specification.

## 22. Non-functional Requirements

| ID | M02 requirement | Metric/assertion | Planned evidence | Owner |
| --- | --- | --- | --- | --- |
| L1-NFR-01 | Production TLS verification | VERIFY_FULL/VERIFY_CA only; local disabled mode rejected elsewhere | TLS matrix | M02 runtime |
| L1-NFR-02 | Secret isolation | zero canary occurrences in all captured sinks | secret scan | M02/runtime |
| L1-NFR-03 | Egress/SSRF defense | allowlist before/after DNS; private/metadata/rebinding/redirect fail closed | security suite | M02 runtime |
| L1-NFR-05 | Read-only provider use | zero write/delete/side-effect operations | permission/prohibited audits | adapters |
| L1-NFR-07 | Latency | healthy validation p95 ≤20s; discovery ≤60s for 100 SQL relations, 100 Mongo collections, 1,000 object/file entries, 200 OpenAPI operations, or 200 MCP descriptors | latency/resource report | M02 + M03 timing |
| L1-NFR-08 | Bounded output/memory | 1 MiB public payload/10 MiB manifest-handoff policy; no unbounded provider result | oversize/resource test | M02 + M03 contract |
| L1-NFR-09 | Pagination | page ≤1,000; provider pagination used | page/checkpoint test | adapters |
| L1-NFR-14 | Correlation | trace/source/config/run/adapter-version IDs when applicable | structured trace | M02 runtime |
| L1-NFR-15 | Metrics | error/latency/attempt/cleanup metrics; no display-name label | schema/cardinality test | observability |
| L1-NFR-16 | Redacted logs | no provider body or secret | snapshot/scan | observability |
| L1-NFR-18 | Dependency direction | domain/application import no provider SDK | architecture test | M02 owner |
| L1-NFR-19 | Test depth | adapter contract branch coverage ≥80%; AC/prohibited assertions mandatory | coverage/conformance | test owner |
| L1-NFR-20 | Compatibility | versioned contracts checked; breaking change cannot release as minor | schema/consumer diff | contract owners |
| L1-NFR-21 | Quality gates | format, lint, strict type, architecture, dependency, secret, contract gates; no skip/xfail completion claim | gate report | M02 owner |

## 23. Edge and Failure Cases

| Cases | Expected result/error | Retry | Secret/network | Cleanup | Evidence |
| --- | --- | --- | --- | --- | --- |
| Missing adapter/version/incompatible major | NOT_FOUND/UNSUPPORTED before factory | No | Neither | None | resolver/CP02 failure |
| Checksum mismatch or conflicting package | INTEGRITY_FAILED, fail closed | No | Neither | None | integrity tests |
| ENABLED→DEPRECATED/DISABLED; grace expiry | warning or block new work; lifecycle signal only | No automatic | none for blocked work | close at policy boundary | status/C07 tests |
| Create request without pin | M01 selects by source type + approved baseline major before DRAFT persistence; failure creates no DRAFT | No | Neither | None | selection/atomicity tests |
| Runtime/config/manifest/protocol unsupported | UNSUPPORTED/PROTOCOL | No | no network if knowable | close negotiated session | compatibility/MCP audit |
| Revoked/wrong secret; exception contains token | AUTHENTICATION/CONFIG sanitized | No unless resolver transient | resolution may occur | release bundle/client | scan/snapshot |
| Expired cert/hostname mismatch | TLS fail closed | No | handshake only | close socket | TLS suite |
| Private DNS/rebinding/cross-host redirect | policy denial | No | no final provider call | close resolver/socket | SSRF evidence |
| Rate limit/timeout/transient network | stable retryable category | Yes within budget | both may occur | close each attempt | retry trace |
| Partial/duplicate/expired cursor | safe cursor/error, deterministic dedupe, no silent restart | category-dependent | usually both | close page/client | page/determinism tests |
| Cancel during connect/page | cancellation; no more retry/page | No | may be open | close ≤2s | AC09 trace |
| Close after partial init or twice | no leak; idempotent per final contract | N/A | no new I/O | bounded safe close | cleanup suite |
| Hidden SDK retry | conformance failure | No nested retry | operation-dependent | cancel/close | attempt-count test |
| Oversized/unstable metadata | RESOURCE_LIMIT or bounded canonical page | normally No | may open | close; safe cursor only if reviewed | resource/determinism |
| Recursive/external/compressed OpenAPI | CONFIG/RESOURCE_LIMIT/UNSUPPORTED | No | allowlisted origin only | close response/parser | malicious fixture |
| Mongo without validator | UNAVAILABLE, no inference | No | network | normal | command audit |
| S3 lacks version/checksum | optional absent/null, no synthesis | No | network | normal | boundary fixture |
| Drive shortcut/trashed/shared drive | deterministic scoped metadata; no content follow | transient only | network | normal | parity fixture |
| Error contains query/header/body | redact before boundary; INTERNAL if unsafe to map | normally No | original-dependent | close all | body/secret scan |
| Layer 1 calls reader | architecture/composition failure | No | Neither | None | public-surface test |
| Layer 2 imports internals | architecture failure | No | Neither | None | consumer/import test |

## 24. Contract and Dependency Map

All candidates remain unbaselined by this specification.

### Candidate identity and governance

| Candidate | Owner / implementation owner | Consumers | Purpose | Prohibited use | Version/compatibility |
| --- | --- | --- | --- | --- | --- |
| L1-C03 AdapterDescriptorV1 | M02 | M01, M03, registry tooling | exact identity/status/capability/compatibility | factory/client/secret/internal path | DRAFT 1.0; breaking semantics/removal → major |
| L1-C04 TechnicalValidationV1 | M02 semantics/producer; M03 run owner | M03 | sanitized validation result/evidence | run state, body/exception/secret | DRAFT 1.0; compatible optional additions only |
| L1-C05 TechnicalDiscoveryV1 | Proposed M03 port owner; M02 implementation; DTO owner BLOCKING | M03/manifest mapping | paged neutral structure/cursor | manifest ownership, SDK object, payload | DRAFT 1.0; breaking shape → major |
| L1-C07 reader capability | lifecycle M03; capability M02; revoke intent M01 | Layer 2/M02 resolver | bind reference to adapter/config/scope/capability | M02 lifecycle write/secret | REVIEWED_DEPENDENCY; joint compatibility review |
| L1-C10 Public Connector SDK | Layer 1 public; M02 capability | Layer 2 | neutral reader surface | Layer 1 orchestration/internal types | DRAFT 1.0; reviewed capability evolution |
| NormalizedAdapterErrorV1 | M02 | M03, Layer 2 mapper, L1-C09 mapper | stable sanitized failure | native error/body/header/secret | DRAFT 1.0; meaning immutable in minor |
| ProviderCursorV1 | M02 semantics; M03 opaque storage | M03/adapters | resume technical pages | ingestion checkpoint/loggable raw token | DRAFT 1.0; version/binding required |
| AdapterCompatibilityReportV1 | M02 | M01, M03, release tooling | compatibility decision/reasons | pin mutation/lifecycle write | DRAFT 1.0; unknown decision fails closed |

### Candidate shape, classification, and gates

| Candidate | Required fields | Optional/enum/size | Secret & payload class | Error/retry | Examples/tests | REVIEWED / BASELINE |
| --- | --- | --- | --- | --- | --- | --- |
| C03 | schema,key,version,type,supported versions,capabilities,runtime,status,checksum | warnings/deprecation optional; unknown enum rejected; ≤64KiB | no secret/payload | resolver uses ErrorV1 | six valid, deprecated boundary, bad checksum/status; producer+M01/M03 | reviewed fields/policy; then exact resolver compatibility pass |
| C04 | schema,adapter,operation,outcome,timing,permission evidence | safe status optional; ≤1MiB; unknown outcome rejected | no secret/payload | one normalized error or success; classification only | success, permission boundary, secret invalid; producer+M03 | reviewed sanitization/size; then six producers+consumer pass |
| C05 | schema,adapter,source/config IDs,structure page,order metadata | cursor/revision optional; ≤1,000 items/1MiB; kind policy explicit | no secret/payload | partial-page rule explicit | provider pages, missing optional boundary, payload invalid; producer+M03 | resolve owner/shape; then six-source page/determinism pass |
| C07 part | schema,reference/source/config/adapter/scope/capability/status/expiry | lifecycle fields M03; unknown fails closed | no secret; metadata only | revoked/expired non-retryable until new ref | active, grace/expiry, secret invalid; M03+M02/L2 | split ownership/safe stop; then lifecycle/capability tests pass |
| C10 | schema,reference view,capability,open/page/close envelopes,adapter | neutral cursor/diagnostics; source-specific limits; unknown fails | no secret; payload allowed only in L2 page envelope | normalized SDK error; ingestion retry L2 | record/object/API/MCP, revoke boundary, internal-type invalid; M02+L2 | surface/classification approved; then L2 consumer pass |
| ErrorV1 | schema,code,category,retryable,message,operation,attempt,fingerprint | safe status optional; bounded; unknown rejected | no secret/payload/body | retryability normative | transient/auth/secret invalid; mapper+consumers | catalog/redaction approved; then snapshot/scan/consumer pass |
| CursorV1 | schema,adapter,source/config/run binding,kind,value/checksum | expiry/page optional; max size TBD; unknown rejected | no secret/payload | expired/incompatible no silent restart | valid, expired, cross-adapter/oversize; producer+M03 restore | encoding/size approved; then resume/corruption pass |
| CompatibilityReportV1 | schema,pin,decision,dimensions,reasons | warnings/grace optional; ≤256KiB; unknown fails | no secret/payload | incompatibility non-retryable until change | compatible, deprecated, checksum/runtime invalid; resolver+consumers | decisions approved; then full matrix/gates pass |

No final schema/implementation may be created while ownership or blocking semantics remain unresolved.

Allowed flow: `M01 L1-C01/L1-C02 → M03 consumer orchestration/port → M02 implementation → provider`; and `M03 L1-C07 view → M02 L1-C10 reader → Layer 2`. M01 never imports M02 implementation; M02 never imports M01/M03 internals; M03 never imports provider SDK; Layer 2 never imports M02 internals.

## 25. Current Integration Constraints

| ID | Status | Constraint/mismatch and required owner |
| --- | --- | --- |
| M02-CL-01 | **RESOLVED — decision A** | Extend the M01 consumer-owned descriptor reader port so its lookup request carries `source_type` plus the exact `AdapterPin` (`key`, `version`, `checksum`). M02 implements that port from its registry. M01 may validate the returned descriptor but must not enumerate M02 registry internals or choose an adapter by source type alone. |
| M02-CL-02 | **RESOLVED — decision A** | Before a new `SourceConfigVersionV1` DRAFT is persisted, the M01 application workflow queries the public M02 descriptor boundary using `source_type` and the approved baseline-major policy, selects one exact pin, and persists that pin atomically with the DRAFT. The persisted pin is immutable. Request-layer omission may be accepted only before this selection; no persisted DRAFT or PUBLISHED config produced by the target flow may be unpinned. Wave S2 must version the L1-C02 change compatibly rather than silently making the current optional field required in place. |
| M02-CL-03 | **RESOLVED design; review still required** | The plan assigns C03/C04/C10 and supporting error/cursor/compatibility semantics to M02; the M01 descriptor-reader port remains M01-owned; C05 and its consumer port are M03-owned with M02 as producer/implementation. C10 permits business payload only in `ReaderPageV1` for Layer 2. Strict v1 schemas and examples are design candidates; implementation remains gated on contract review/maturity promotion. |
| M02-CL-04 | **BLOCKING production activation, not specification** | Global composition is disabled. CP02 uses a deterministic harness; production activation requires a separate approval/evidence gate. |

Wave S2 also reconciles integration traceability, stale NOT_IMPLEMENTED README banners, M02 architecture/contract verification, and preserves M01 pending real-PostgreSQL CP01 proof as a separate obligation.

## 26. Checkpoint L1-CP02 Preparation

L1-CP02 is an integration checkpoint, not a module/spec.

**Preconditions**: M01 deterministic CP01 flow available with pending environment proof disclosed; C03/C04/C05/relevant C10 BASELINE through Wave S2; fake SecretResolver with synthetic secret; PostgreSQL sandbox or deterministic provider; architecture, producer/consumer, secret-scan, and failure tests available.

**Flow**: Published PostgreSQL L1-C02 → exact pin → checksum → SecretBundle → technical validation → technical discovery → neutral DTO → cleanup.

**Assertions**: exact pin/no upgrade; no provider type across boundary; no secret; no business SELECT; normalized error; timeout/cancellation/attempt/cleanup policy; M01 imports no M02 implementation; M02 accesses no M01 repository; M03 consumes DTO without provider SDK.

**Future evidence**: conformance report, statement audit, sanitized logs/traces, producer/consumer report, secret scan, dependency report, integration trace, failure paths. No PASS is claimed here.

## 27. Traceability

| Requirement group | ACs | Scenarios | Contracts | Test/evidence |
| --- | --- | --- | --- | --- |
| BR01/03 | AC01–02 | MS01–04/20 | C03, CompatibilityReport | resolver/integrity/CP02 |
| BR02 | AC03–08/12 | MS05/17/18 | C04/C05/C07/C10 | public-surface/consumer/import |
| BR04 | AC09/11 | MS05/08 | C04/ErrorV1 | secret/cleanup |
| BR05 | AC04–09 | MS07/08/11–16 | C05/CursorV1 | timeout/page/resource |
| BR06 | AC09–10 | MS09–10 | ErrorV1 | retry/cancel trace |
| BR07/08/09/10/11/12 | AC03/04/05/06/07/08 | MS11–16 | C04/C05 | six provider audits |
| BR13 | AC09–11 | MS06/08–10 | ErrorV1 | taxonomy/redaction/fault |
| BR14 | AC12 | MS01/07/17/19 | all | compatibility/conformance |

CP02 exact-pin maps to BR01/03, AC01–02, NFR20; neutral boundary to BR02/14, AC12, NFR18/20; no-secret to BR04/13, AC11, NFR02/16; no business read to BR07, AC03, NFR05; normalized retry to BR06/13, AC09–10; cleanup to BR04/05, AC09; dependency direction to BR02, NFR18/21.

`integration/layer1/traceability.md` remains DRAFT and its “module identifiers do not exist yet” statement is stale. Wave S2 must reconcile it; this cycle does not edit it or claim repository-wide traceability complete.

## 28. Acceptance Evidence

Required later, not claimed now:

- Descriptor schema plus valid/boundary/invalid examples; registry resolution and integrity tests.
- Common conformance suite and six-source matrix.
- Secret non-serialization scan; sanitization snapshot.
- Timeout/cancellation/close/retry/page/checkpoint/determinism tests.
- Backward-compatibility and compatibility reports; dependency/import report.
- Provider permission/prohibited-operation audits.
- PostgreSQL statement, Mongo command, S3/MinIO operation, Drive request, REST access, and MCP method audits.
- Layer 2 reader consumer test; CP02 bundle; NFR latency/resource/cardinality/oversize/security reports.

Evidence records contract/adapter/fixture versions, commit, environment, requirement IDs, and sanitized result. Manual demo alone is insufficient.

## 29. Assumptions

- The referenced Layer 1 design/process tabs are the highest-priority architecture sources.
- L1-C02 v1.0 remains wire-compatible and continues accepting historical null pins; coordinated M01 business logic changes make exact pins mandatory for every new DRAFT. Declaring the field schema-required is deferred to a reviewed major-version migration.
- Exactly six source types remain baseline.
- The 30-day grace period, budgets, thresholds, and common retry policy remain baseline until reviewed change.
- SecretResolver/context/cancellation/test harness arrive through reviewed boundaries; implementation is plan-stage.
- Optional provider metadata is absent/null rather than inferred from business data.
- Reader code may be M02-owned but business reads execute only in Layer 2 context.
- M01 environment gaps and global activation remain independent from M02 specification readiness.

## 30. Open Questions

1. **M02-CL-01 — resolved (A):** M01 extends its consumer-owned descriptor reader request with `source_type + AdapterPin`; M02 supplies the registry-backed implementation.
2. **M02-CL-02 — resolved (A):** M01 selects through the public M02 boundary and atomically persists an immutable exact pin before creating the DRAFT; contract versioning must preserve compatibility with existing L1-C02 consumers and fixtures.
3. **M02-CL-03 — resolved in plan:** C05/consumer port belongs to M03 with M02 as implementation; C10 belongs to M02 and permits payload only in the Layer 2 `ReaderPageV1`. Operational size/performance limits remain deferred, while contract review still gates implementation.
4. **M02-CL-04 (separate future gate):** name the later approval/evidence owner for global composition without making it a CP02 precondition.

Questions 1–3 are closed at the business-logic and contract-design level. Question 4, plus environment, security-hardening, and performance-engineering work, is deferred and authorizes no bootstrap or production-environment change in this phase.

## 31. Specification Risks

| Risk | Impact | Mitigation/owner |
| --- | --- | --- |
| Source-type-only lookup | wrong version/checksum accepted | CL-01 and exact resolver tests |
| Optional pin reaches publish | non-reproducible selection | CL-02 and immutable publish gate |
| Discovery ownership ambiguous | cross-import/duplicate DTO | Wave S2 C05 decision |
| Reader wired into Layer 1 | business payload boundary violation | package/composition architecture tests |
| Hidden retry/native object leak | wrong audit/timing/provider coupling | attempt/public-type conformance |
| Metadata expands to business read | privacy/scope violation | provider audits/minimum credentials |
| Sanitization misses body/header/query | secret/payload leak | canary scan across sinks |
| Cursor unversioned | duplicate/omitted metadata | CursorV1 corruption/expiry/resume tests |
| Disabled grace split unclear | inconsistent new/old behavior | C03/C07 lifecycle consumer tests |
| Stale reset docs treated as truth | false maturity claims | Wave S2 evidence-led reconciliation |
| CP02 treated as feature/manual demo | ownership drift/weak proof | integration-only reproducible bundle |
| M01 pending PostgreSQL proof hidden | false Layer 1 readiness | independent CP01 environment status |

## 2026-10-15 Operational Composition Consumer Delta

L5-M01 consumes only catalog and capability-decision contracts. Browser request handlers never
invoke a provider. Main Layer 1 composition may bind executable adapters to workers only after
conformance; all initial definitions remain non-AVAILABLE and deterministic adapters are fixtures,
not production success paths.

# Wave A executable-adapter delta (2026-10-16)

MongoDB, S3-compatible and Google Drive share this canonical module spec. Each adapter accepts an
SDK-compatible client behind a provider-neutral port, normalizes failures, bounds pages, cleans up
resources and exposes metadata only. MongoDB is limited to ping/hello, database/collection,
declared-validator and index metadata; S3 to HeadBucket/ListObjectsV2; Drive to files.list with an
explicit field mask. `find`, `aggregate`, `sample`, GetObject, download, export, thumbnail and media
reads are outside the port.

Deterministic protocol-emulator tests are executable evidence for the reviewed command surface but
are not live-provider or final regression evidence. Therefore all three Wave A definitions are
`BETA`, advertise config schema `1.0`, remain VIEW-only and MUST NOT create/validate/discover through
the canonical policy until live or approved reference-environment evidence and the 85% quality gate
pass. PostgreSQL remains catalog-only and unchanged.

## Provider-aware asset normalization delta (2026-10-23)

- Google Drive discovery preserves the provider hierarchy `drive/root -> folder -> file`. Folders
  are container nodes and are never published as file assets; file identity is based on the stable
  provider identifier, while name and path remain display metadata.
- Provider timestamps are normalized to UTC, nullable provider metadata remains nullable, and the
  normalized item sequence is canonical before downstream checksumming.
- Eligibility policy `asset-eligibility-v1` classifies PDF, DOCX and TXT as `ELIGIBLE`; shortcuts
  and unconfirmed/unknown MIME as `NEEDS_REVIEW`; and Google-native documents, images, CSV,
  spreadsheets, database dumps and other unsupported data as `OUT_OF_SCOPE`. Eligibility means
  handoff eligibility only and never proves that content was read.
- Trashed Drive items are excluded from candidates and counted in discovery metrics. The adapter
  remains metadata-only and makes no download, export, thumbnail or content call.
- MongoDB retains `database -> collection -> index`, uses declared technical metadata only and
  never reads documents or sample content.

This delta is automated contract evidence only. Google Drive remains development-gated and no
production promotion or live-provider acceptance is claimed.

