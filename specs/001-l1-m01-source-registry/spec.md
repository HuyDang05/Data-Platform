# Module Specification: L1-M01 — Source Registry & Connection Configuration

**Status**: DRAFT  
**Owner**: Layer 1 / L1-M01  
**Boundary**: Layer 1 — Source Registry & Connection Configuration  
**Date**: 2026-10-11  
**Method**: Module-first, contract-first, incremental integration through checkpoints

## 1. Module Identity

- **Module ID**: `L1-M01`
- **English name**: Source Registry & Connection Configuration
- **Vietnamese name**: Đăng ký nguồn dữ liệu và cấu hình kết nối
- This is the one canonical specification for L1-M01. Source types, endpoints, capability increments and checkpoints do not receive separate specifications.
- All contracts named here remain DRAFT until Wave S2 Contract Convergence. This document makes no implementation or BASELINE claim.

## 2. Purpose and outcomes

L1-M01 is the sole source of truth for logical-source identity, organization, configured endpoint and discovery/read scope, credential-reference binding, technical/business owners, source lifecycle, immutable configuration versions, M01 command-idempotency decisions and M01-generated lifecycle/audit intent.

It lets authorized actors determine, without contacting a provider: which source is managed; its organization/type/kind; the sanitized endpoint, scope and credential reference for each version; its owners and lifecycle; which version is DRAFT/VALIDATED/PUBLISHED; and who changed it, when and why.

Observable outputs are Source Registration, immutable Source Config Versions, lifecycle transitions, sanitized management projections, audit records and lifecycle/outbox intents. M01 never opens a provider connection or resolves raw credentials.

### Business success criteria

- **SC-01**: Every accepted create produces exactly one DRAFT source and config v1; an equal replay within 24 hours creates no duplicate source, version, audit or outbox intent.
- **SC-02**: Every source has at most one PUBLISHED version; creating a new DRAFT never interrupts the existing PUBLISHED version.
- **SC-03**: All six source types accept only their own endpoint/scope shape; cross-type and unknown fields fail before partial mutation.
- **SC-04**: Every committed mutation is attributable to actor, request and correlation context and has an append-only audit path.
- **SC-05**: Public projections alone reconstruct identity, current lifecycle, published version and sanitized history without provider/internal repository access.
- **SC-06**: BR01–BR12 all map to ACs; AC01–AC12 all name a future automated test type and evidence artefact.

## 3. Scope

### In scope

- Register exactly `POSTGRESQL`, `MONGODB`, `S3_COMPATIBLE`, `GOOGLE_DRIVE`, `REST_OPENAPI` and `MCP_SERVER`.
- Normalize identity, derive source kind, validate owner/reference relationships and enforce permanent organization-scoped key uniqueness.
- Statically validate discriminated endpoint/scope configurations without external I/O.
- Create sequential immutable config versions while preserving the current published version.
- Manage lifecycle commands, gates, idempotency, optimistic concurrency and safe failures.
- Provide sanitized management/history/audit/allowed-action projections and public contracts for M02/M03/L5.
- Persist M01 audit and lifecycle/outbox intent without writing another module's state.
- Prepare CP00 and CP01 with controlled fakes/stubs.

| Source type | Derived source kind |
| --- | --- |
| `POSTGRESQL` | `RELATIONAL_DATABASE` |
| `MONGODB` | `DOCUMENT_DATABASE` |
| `S3_COMPATIBLE` | `OBJECT_FILE_STORAGE` |
| `GOOGLE_DRIVE` | `OBJECT_FILE_STORAGE` |
| `REST_OPENAPI` | `API` |
| `MCP_SERVER` | `AGENT_PROTOCOL` |

Client input MUST NOT contain `source_kind`.

### Out of scope

Secret resolution; provider DNS/TCP/TLS/auth probes; validation/discovery runs; adapter implementation/registry; metadata discovery; manifest/fingerprint/change classification; Connector Read Reference ownership; business record/document/file reads; REST business operations; MCP resource/tool calls; sampling/profiling; enrichment/review; Layer 2 ingestion; replication/CDC; catalog publishing; raw/curated/vector/graph storage; and UI implementation.

M01 does not add source types, create provider-specific specs, access M02/M03 implementations/databases, or make L5/L2 another source of truth. Environment topology, performance benchmarking and operational security hardening are deferred in this business-logic pass. Contract-required no-raw-credential behavior remains because removing it would change BR03/05/08/12 and AC02/12.

## 4. Actors and Consumers

| Actor / consumer | Allowed behavior | Forbidden behavior |
| --- | --- | --- |
| `PLATFORM_ADMIN` | Create source/config; set owner; publish; disable; archive; read sanitized history/audit | View raw secrets; bypass gates |
| `INTEGRATION_ENGINEER` | Create DRAFT versions; propose owner while DRAFT; read permitted history; publish when authorized | Archive; mutate immutable versions |
| `DATA_OWNER` | Read owned-source projection; participate in external scope approval | Change credential without `integration:write`; archive |
| `LAYER5_SERVICE` | Use versioned management contract and allowed actions | Keep an authoritative copy; receive raw secret/business payload |
| `L1-M02` / `L1-M03` | Consume M01 public contracts | Import M01 repository, ORM or internal services |
| `LAYER2_SERVICE` | No M01 management role | Access M01 internal storage; treat M01 as manifest/reference owner |

Every management request has authenticated `principal_id`, `organization_id`, `roles` and `correlation_id`. Organization comes from access context; a client filter never broadens it.

## 5. Responsibility and Source of Truth

M01 owns Logical Source, Source Registration, Source Config Version, identity/type/kind, endpoint/scope, credential-reference binding, owners, source/config lifecycle, M01 idempotency decisions and M01 mutation audit/lifecycle intent.

M02 owns adapter descriptor/capability/compatibility. M03 owns validation/discovery runs, observed health, manifest and Connector Read Reference state. Health shown by M01 is a read-only projection, never lifecycle. Archive is logical/terminal and never releases `source_key` or destroys history.

## 6. Domain Vocabulary

- **Logical Source**: Stable identity across endpoint/scope/credential changes.
- **Source Config Version**: Immutable endpoint, scope, credential ref, TLS profile ref, adapter pin and discovery-policy snapshot.
- **Published Config**: Sole version currently authorized for downstream use.
- **Credential Reference**: External credential identifier, not credential material.
- **Observed Health**: M03-owned observation projected for management.
- **Revoke Intent**: Durable M01 request asking the M03-owned reference lifecycle to revoke affected references.
- **Canonical Request**: Normalized command used for replay comparison without retaining a sensitive raw body.

## 7. Module Scenarios

| ID | Priority | Observable behavior | Links |
| --- | --- | --- | --- |
| MS-01 | P1 | Register valid source; observe one DRAFT source/config v1 and no provider I/O. | BR01–05, AC01 |
| MS-02 | P1 | Reject secret-bearing/wrong discriminated config with no partial record. | BR03, BR08, AC02/07 |
| MS-03 | P1 | List/filter/get stable, sanitized same-organization projections. | BR10, AC12 |
| MS-04 | P1 | Create new DRAFT while old PUBLISHED remains effective. | BR07, AC05 |
| MS-05 | P1 | Update metadata/owner with current ETag; reject stale ETag. | BR06/11, AC06 |
| MS-06 | P1 | Publish when all same-version facts pass; supersede old version. | BR09, AC08 |
| MS-07 | P1 | Reject publish with safe failed-gate list and preserve publication. | BR09, AC08 |
| MS-08 | P1 | Disable with reason; commit revoke intent and verify fake downstream at CP01. | BR09/12, AC09 |
| MS-09 | P1 | Archive safely, retain history and reject later mutation. | BR09/10, AC10 |
| MS-10 | P1 | Replay equal command or conflict on changed payload. | BR11, AC04 |
| MS-11 | P1 | Deny unauthorized/cross-org actor without existence leak. | BR06/12, AC11 |
| MS-12 | P2 | L5 reads management projection/allowed actions without secret/business payload. | BR10, AC12 |
| MS-13 | P2 | M02/M03 consume public contracts without M01 internals. | CP00 |

## 8. Business Requirements

- **L1-M01-BR01 — Đăng ký logical source.** Create accepts organization, key, display name, type, endpoint, scope, credential ref, technical owner and nullable business owner; normalizes/verifies them, generates UUIDv7 ID, atomically creates source + config v1, and rejects duplicate organization + normalized key.
- **L1-M01-BR02 — Phân loại nguồn chính xác.** Derive `source_kind` only from §3 mapping; reject client-supplied kind.
- **L1-M01-BR03 — Cấu hình endpoint theo source type.** Enforce §11 endpoint rules and reject credential material embedded in endpoint/DSN/URI/header configuration.
- **L1-M01-BR04 — Cấu hình scope theo source type.** Enforce canonical scope/allowlists; reject cross-type and unknown fields.
- **L1-M01-BR05 — Credential binding.** Reference must exist, be ACTIVE, same-organization and compatible; M01 stores only the reference/allowed projection; every ref change creates a version.
- **L1-M01-BR06 — Ownership và least privilege.** Technical owner always required; business owner required before first publish; owner changes require authority and audit but do not create manifest versions.
- **L1-M01-BR07 — Immutable config versioning.** Every endpoint/scope/credential/TLS profile/adapter pin/discovery-policy change creates the next DRAFT. Non-DRAFT versions are immutable; later versions require `change_summary` and `created_by`.
- **L1-M01-BR08 — Static validation trước persistence.** Validate discriminated schema, mutual exclusion, required fields, URL, port, glob/pattern, reserved-address policy rule, TLS mode, credential compatibility, secret-in-config and unknown fields as a whole; no partial record on failure.
- **L1-M01-BR09 — Lifecycle command.** Publish/disable/archive follow §10. Disable reason is trimmed 10–500 chars. Archive is PLATFORM_ADMIN-only, from DRAFT or DISABLED, needs unused/unexpired one-time confirmation and is terminal. M01 coordinates revoke via public contract/outbox, never M03 storage.
- **L1-M01-BR10 — Query và filter.** Filter by access-context organization, type, lifecycle, projected health, owner, exact/contains display name; stable cursor on `created_at + source_id`; page size default 50/max 200; all projections sanitized.
- **L1-M01-BR11 — Idempotency và optimistic concurrency.** Create Source/Config, Publish, Disable and Archive require `Idempotency-Key`; same canonical content returns prior result, changed content returns 409 `L1-IDEMPOTENCY-CONFLICT`. Metadata/config-base updates require current `If-Match`; stale gives 412 `L1-VERSION-CONFLICT` and safe current ETag. Replay decision retained 24 hours.
- **L1-M01-BR12 — Audit bắt buộc.** Every committed mutation records actor, action, aggregate, before/after hashes, reason, request/correlation IDs and occurrence time append-only. Required denial evidence must not prove a foreign source exists. Sanitize before snapshot/hash.

## 9. Domain invariants

1. `source_id` is system UUIDv7; organization is mandatory and never hard-coded.
2. Key is trimmed/lowercased, matches `^[a-z][a-z0-9-]{2,63}$`, and remains case-insensitively unique forever per organization.
3. Display name is trimmed Unicode, 3–120 chars, never an integration key.
4. A source has sequential versions and at most one PUBLISHED version.
5. Only DRAFT content is mutable; VALIDATED/PUBLISHED/SUPERSEDED/REJECTED are immutable.
6. New DRAFT never alters current PUBLISHED config/reference.
7. Technical owner is always present; business owner exists before first publish.
8. Technical config changes always create a version.
9. M01 never mutates M02/M03 state through internal repositories/databases.
10. Source lifecycle, config lifecycle and observed health are independent.

## 10. State and Lifecycle Rules

### Source lifecycle

| From | Command / precondition | To | Failure behavior |
| --- | --- | --- | --- |
| none | Valid Create | DRAFT | Validation/uniqueness failure leaves nothing |
| DRAFT | First eligible publish with business owner | ACTIVE | 409 failed publish gate |
| ACTIVE | Publish eligible replacement | ACTIVE | Old version superseded only with successful publish |
| ACTIVE | Authorized Disable + valid reason | DISABLED | No false success if durable revoke responsibility is not accepted |
| DISABLED | Eligible re-activate/publish | ACTIVE | Failed facts preserve state |
| DRAFT/DISABLED | Admin Archive + valid one-time token | ARCHIVED | Other states/actors/tokens rejected |
| ARCHIVED | Any mutation/activate/config/validation/discovery | ARCHIVED | 409 `L1-SOURCE-ARCHIVED`; history/audit readable |

### Config lifecycle

| From | Trigger | To | Rule |
| --- | --- | --- | --- |
| none | Source/config creation | DRAFT | Assign next sequential version once |
| DRAFT | Validation and discovery SUCCEEDED for exact version | VALIDATED | Consume M03 facts, not implementation |
| VALIDATED | Authorized publish + all gates | PUBLISHED | Former published becomes SUPERSEDED with publication decision |
| DRAFT/VALIDATED | Authorized cancellation | REJECTED | Terminal/immutable |
| PUBLISHED | Newer version published | SUPERSEDED | Terminal/immutable |

Publish also requires enabled adapter, manifest candidate age ≤900 seconds, same-version facts and business owner.

## 11. Input and Output Behavior

| Type | Endpoint/config | Scope |
| --- | --- | --- |
| POSTGRESQL | host, port 1–65535, database, TLS; no DSN password | non-empty schemas; optional relation include/exclude glob on `schema.table` |
| MONGODB | hosts or SRV host, database, TLS; no URI userinfo | database; optional collection include/exclude |
| S3_COMPATIBLE | HTTPS endpoint, region, bucket, PATH/VIRTUAL_HOST | same bucket, prefixes, object-key include/exclude globs |
| GOOGLE_DRIVE | `drive_id` or `root_folder_id` | root folders, MIME allowlist, shared-drive flag |
| REST_OPENAPI | HTTPS base URL; exactly one OpenAPI URL/inline ref | GET/POST subset and operation allowlist; M01 never invokes POST |
| MCP_SERVER | HTTPS server; STREAMABLE_HTTP | resource URI/tool/prompt allowlists; store only |

Patterns must be valid; directly contradictory include/exclude is rejected, not silently resolved.

| Type | Allowed credential types |
| --- | --- |
| POSTGRESQL / MONGODB | `USERNAME_PASSWORD`, `X509_CLIENT_CERT` |
| S3_COMPATIBLE | `ACCESS_KEY_SECRET`, `TEMPORARY_SESSION` |
| GOOGLE_DRIVE | `OAUTH2_REFRESH_TOKEN`, `SERVICE_ACCOUNT` |
| REST_OPENAPI | `NONE`, `API_KEY_HEADER`, `API_KEY_QUERY`, `HTTP_BASIC`, `BEARER_TOKEN`, `OAUTH2_CLIENT_CREDENTIALS` |
| MCP_SERVER | `NONE`, `BEARER_TOKEN`, `OAUTH2` |

TLS is distinct from authentication: `VERIFY_FULL`, `VERIFY_CA`, `DISABLED_LOCAL_ONLY`. Environment enforcement is deferred; custom CA/client certificate/private key is represented only by `tls_profile_ref`.

Outputs include dashboard identity/state/owners/published version; sanitized detail/history/ETag/version timeline; and allowed actions derived from authority/state. Health/run/manifest fields remain projections from their owners. UI hiding is never authorization.

## 12. Public contracts

All rows are DRAFT dependencies for Wave S2, not BASELINE declarations.

| Contract | Owner | Consumers | Required purpose | Prohibited use/content | Compatibility / evidence |
| --- | --- | --- | --- | --- | --- |
| `L1-C01 SourceRegistrationV1` | M01 | M02, M03, L5 | Stable identity/classification/organization/lifecycle/owner projection | Internal entities, raw secret, business payload | Versioned; unknown major rejected; schema/example + CP00 consumer validation |
| `L1-C02 SourceConfigVersionV1` | M01 | M02, M03 | Immutable sanitized config/scope/ref/state | SDK objects, raw credential/opaque URI | Versioned immutable instances; six-type producer/consumer fixtures |
| Management command/query projection | M01 by operation | L5-M01/L5-M02 | Commands, queries, ETag/idempotency, history/audit/actions | L5 authoritative copy/business payload | Proposed v1; API schema/example/client tests |
| Lifecycle/audit event + revoke intent | M01 | M03/audit consumers | Durable correlated facts/intents | Direct M03 mutation or claim of completed revoke | Versioned/idempotent; outbox assertions + CP01 fake |
| `L1-C03 AdapterDescriptorV1` | M02 | M01, M03 | Adapter pin/status/capability fact | M02 implementation import | Wave S2 review; fake disabled-adapter gate test |
| Validation/discovery publish facts | M03 | M01 | state, exact version and candidate age | M01 run/manifest ownership or M03 DB read | Versioned query/fact contract + controlled gate fakes |
| `L1-C07 ConnectorReadReferenceV1` coordination | M03 lifecycle; M02 reader capability | M01 uses revoke boundary; L2 consumes | Idempotent revoke acceptance/outcome correlation | M01 editing reference rows | Registry ownership discrepancy resolved in Wave S2; CP01 correlation |
| `L1-C09 ProblemDetailsV1` | Layer 1 API owner (Wave S2 confirm) | L5/API clients | Common safe error shape | Stack/raw response/URI/credential/payload | DRAFT v1; schema/error examples/client test |

M02/M03 consume only public M01 contracts; M01 consumes public facts only. L5 is a consumer, L2 cannot query L1 storage, and final schemas/examples/maturity belong to Wave S2.

## 13. Use cases and ports

Behavioral use cases are Register Source, Create Config Version, Update Metadata/Owner, Get/List, Get History, Publish, Disable, Archive and Read Sanitized Audit.

Required logical boundaries (without implementation choice): M01 source/config persistence; owner-directory validation; credential-reference metadata validation; adapter descriptor fact; validation/discovery publish facts; confirmation-token validation; idempotency decision store; append-only audit; lifecycle/outbox intent; and management surface. Fakes/stubs may satisfy external boundaries for CP01 but do not change ownership.

## 14. Data ownership

Only M01 writes its Logical Source, Config Version, command-idempotency, audit and lifecycle/outbox-intent state. Exact schema/migration/storage/retention mechanism is plan-stage. Future migration must preserve permanent key reservation, version/history immutability and audit references. M01 never writes M02/M03-owned state.

## 15. Error Behavior

| Error | Trigger | HTTP | Retry / mutation | Safe behavior |
| --- | --- | --- | --- | --- |
| `L1-SOURCE-KEY-DUPLICATE` | normalized key exists, including archived | 409 | new key only; none | no foreign-resource disclosure |
| `L1-SECRET-IN-CONFIG` | secret material in config | 422 | correct then retry; none | safe field path/redaction/rule |
| `L1-IDEMPOTENCY-CONFLICT` | same key, changed request | 409 | new key after review; none | no original payload/result disclosure |
| `L1-VERSION-CONFLICT` | stale required ETag | 412 | reload/retry; none | safe current ETag; no auto-merge |
| `L1-CREDENTIAL-TYPE-UNSUPPORTED` | incompatible credential type | 422 | compatible ref; none | no credential locator |
| `L1-PUBLISH-PRECONDITION-FAILED` | any publish gate fails | 409 | after facts change; none | all safe failed-gate IDs |
| `L1-SOURCE-ARCHIVED` | prohibited archived-source command | 409 | no; none | state/action only to authorized actor |
| `L1-FORBIDDEN` | insufficient action/org authority | 403 | after authority change; none | safe denial evidence, no existence leak |

Validation problems carry `error_code`, applicable `field_path`, safely redacted rejected value when useful, `rule_id` and `correlation_id`. No stack trace/raw downstream response is returned. Final shape belongs to L1-C09 convergence.

## 16. Security and failure model

This pass does not define a complete security architecture. It retains locked business/contract behavior: organization-scoped decisions, action authorization, credential references instead of raw values, secret-in-config rejection, sanitized projections/errors, append-only audit intent, idempotent commands, stale-write rejection, and atomic M01 state+audit+outbox intent.

Provider timeouts/retries, network egress, deployment secret providers, environment profiles and operational controls are deferred. Failure after an M01 write but before required audit/outbox cannot report success; those M01 effects form one business commit. Downstream revoke completion is not faked: M01 reports only the outcome permitted by the reviewed coordination contract.

## 17. Non-functional Requirements

No new NFR is baselined in this pass. Per the current user scope, environment, performance and broad security NFRs are deferred to a dedicated clarification before planning. Design references `L1-NFR-02`, `04`, `06`, `08`, `09`, `10`, `11`, `14`, `16`, `17`, `18`, `19`, `20` and `21` are traceability reminders only; they are not claimed satisfied or fully specified.

Locked business limits—24-hour idempotency retention, 1–200 page size, one published config, no partial mutation and versioned contracts—remain normative business behavior.

## 18. Edge and Failure Cases

**M** = business mutation; **A** = audit/security evidence; **R** = safe retry.

| Case | Expected/error behavior | M | A | R | Link |
| --- | --- | --- | --- | --- | --- |
| Key differs only by case or belongs to ARCHIVED source | 409 duplicate; old source unchanged | No | safe attempt policy | New key only | AC03 |
| Display name is whitespace | 422 at `display_name` | No | validation | corrected | BR01 |
| Organization differs from access context | 403 without existence disclosure | No | denied | valid context | AC11 |
| Owner absent/cross-organization | reject owner safely | No | validation/denied | valid owner | BR06 |
| Credential absent/inactive/revoked/cross-org | reject before persistence | No | validation | active same-org ref | BR05 |
| Incompatible credential type | 422 unsupported type | No | validation | compatible ref | AC07 |
| Credential rotates; endpoint/scope unchanged | create next DRAFT, old version unchanged | Yes | mutation | idempotent | AC05 |
| DSN password, Mongo userinfo, query token or secret header | 422 secret-in-config at safe path | No | never secret snapshot | after removal | AC02/12 |
| HTTP where HTTPS required | 422 scheme rule | No | validation | corrected | BR03 |
| Port outside 1–65535 | 422 port rule | No | validation | corrected | BR03 |
| Invalid glob or contradictory include/exclude | 422 scope rule | No | validation | corrected | BR04 |
| Cross-type/extra/typo field | 422 discriminated/unknown field | No | validation | corrected | MS-02 |
| Same idempotency key/request | return original result; no duplicate effects | No new | No new | safe | AC04 |
| Same key/different request | 409 idempotency conflict | No | conflict evidence | new key after review | AC04 |
| Two concurrent metadata/config updates | at most one current ETag wins; stale gets 412 | ≤1 | committed only | reload | AC06 |
| Two concurrent publishes | at most one effective publication; no duplicate effects | ≤1 | committed only | canonical replay | BR11/AC08 |
| Config change after ARCHIVED | 409 archived | No | rejected action | No | AC10 |
| Missing/short/long disable reason | 422 reason rule | No | validation | corrected | BR09 |
| Archive by non-admin or expired/used token | 403 or precondition code finalized in L1-C09 | No | safe denial | proper authority/token | AC10/11 |
| Publish without business owner | 409 failed gate | No | attempt evidence | assign owner | AC08 |
| Publish fact belongs to other config | 409 failed gate; current publication unchanged | No | attempt | same-version facts | AC08 |
| Adapter disabled or candidate older than 900s | 409 failed gate | No | attempt | eligible/fresh facts | AC08 |
| New version while old is PUBLISHED | new DRAFT; old remains PUBLISHED | Yes | version audit | idempotent | AC05 |
| Page size >200 | 422 query validation | No | none required | ≤200 | BR10 |
| Client forges organization filter | reject/ignore broadening; scope to context | No | denied | valid filter | AC11 |
| Audit candidate needs redaction | sanitize before hash or fail whole mutation | No partial | no unsafe audit | safe retry | AC12 |
| Failure after source write, before audit/outbox | roll back M01 business commit | No committed partial | external safe failure | idempotent retry | BR12 |
| Response lost after commit | replay original result without duplicates | No new | No new | safe | AC04 |

## 19. Acceptance Criteria

| ID | Given / When / Then | Requirement links | Expected test | Expected evidence (not yet claimed) |
| --- | --- | --- | --- | --- |
| L1-M01-AC01 | **Given** unused key, password-free PostgreSQL endpoint, `public` schema and valid `USERNAME_PASSWORD`; **When** PLATFORM_ADMIN creates with idempotency key; **Then** one DRAFT source + config v1, 201, no provider call/secret resolution/raw secret. | BR01–05/08/11/12 | API integration + unit | aggregate/response, fake no-call, audit/outbox snapshots |
| L1-M01-AC02 | **Given** password-bearing PostgreSQL DSN; **When** create/version runs; **Then** 422 `L1-SECRET-IN-CONFIG`, safe field path, no source/config/password audit, rejected-config observation expected. | BR03/08/12 | property + secret scan | problem example, zero mutation, scanner report |
| L1-M01-AC03 | **Given** `crm-primary` exists in any lifecycle; **When** creating `CRM-PRIMARY`; **Then** 409 duplicate, no new source and old source unchanged; archived key remains reserved. | BR01 | property + API | normalization/uniqueness report |
| L1-M01-AC04 | **Given** same key/request; **When** replayed; **Then** same ID/version/result and no duplicate row/audit/outbox; changed payload gives 409 conflict. | BR11/12 | idempotency/fault integration | replay matrix/effect counts |
| L1-M01-AC05 | **Given** ACTIVE source with v3 PUBLISHED; **When** scope changes; **Then** v4 DRAFT, v3/reference remain current until cutover, no in-place edit. | BR07/11 | domain + API | version timeline/current publication |
| L1-M01-AC06 | **Given** ETag changed; **When** stale `If-Match` updates; **Then** 412 version conflict, no overwrite and safe current ETag. | BR06/11 | concurrency integration | competing-client trace/final aggregate |
| L1-M01-AC07 | **Given** S3 + `HTTP_BASIC`; **When** config is created; **Then** 422 unsupported type and no persistence; allowed S3 types pass this rule if otherwise valid. | BR05/08 | parameterized domain/API | compatibility matrix |
| L1-M01-AC08 | **Given** DRAFT or missing/mismatched/disabled/stale publish facts; **When** publish; **Then** 409 failed gate lists safe failures and current publication stays unchanged. | BR06–09/11 | fake M02/M03 integration | gate matrix/before-after state |
| L1-M01-AC09 | **Given** ACTIVE source/reference; **When** authorized disable with valid reason; **Then** M01 commits DISABLED + correlated revoke intent/audit without M03 DB access; CP01 fake observes idempotent REVOKED outcome; no false success. | BR09/11/12 | outbox integration + CP01 | transaction, fake correlation, architecture test |
| L1-M01-AC10 | **Given** DISABLED source + valid token; **When** admin archives; **Then** terminal ARCHIVED, later mutation/validation/discovery gets 409 archived, history/audit readable, no physical delete. | BR09/10/12 | lifecycle/API | transition/history assertions |
| L1-M01-AC11 | **Given** DATA_OWNER lacks `integration:write`; **When** changing credential ref; **Then** 403 forbidden, no mutation, safe denial audit and no foreign-source disclosure. | BR05/06/12 | authorization/tenant | denial/audit snapshots |
| L1-M01-AC12 | **Given** sensitive fixtures; **When** list/detail/audit/error/log/telemetry representations are produced; **Then** no raw URI/token/password/private key/Authorization/business payload. | BR03/05/10/12 | projection + secret scan | sanitized snapshots/scanner report |

## 20. Traceability

| BR | Acceptance coverage |
| --- | --- |
| BR01 | AC01, AC03, AC04 |
| BR02 | AC01, AC07 |
| BR03 | AC01, AC02, AC12 |
| BR04 | AC01, AC02, AC05 |
| BR05 | AC01, AC07, AC11, AC12 |
| BR06 | AC06, AC08, AC11 |
| BR07 | AC05, AC08, AC10 |
| BR08 | AC01, AC02, AC07, AC12 |
| BR09 | AC08, AC09, AC10 |
| BR10 | AC10, AC12 |
| BR11 | AC01, AC04, AC06, AC08, AC09 |
| BR12 | AC01, AC04, AC09, AC10, AC11, AC12 |

Scenario links are in §7; contract links in §12; AC test/evidence links in §19. Deferred NFRs have no completion claim and require later verification mapping.

## 21. Acceptance Evidence

Expected future evidence: domain/unit and normalization property reports; API integration; six-type fixtures; idempotency/recovery; ETag concurrency; lifecycle assertions; permission/organization isolation; sanitized error/log/audit snapshots; secret scan; schema/compatibility; import-boundary report; migration-from-empty at implementation; CP00 consumer report; CP01 fake M02/M03 result; and BR → AC → test → evidence report.

This specification claims none currently exists or passes.

## 22. Acceptance checkpoints

### L1-CP00 — Contract compile and consumer compatibility

- **Entry**: M01/M02/M03 specs and DRAFT schemas/examples available.
- **Result**: M01 registration/config/management/event examples validate for named consumers; version, unknown-field and error semantics agree.
- **Boundary**: consumer validators/stubs only; no provider/M02/M03 implementation import.
- **Evidence**: schema/example, consumer compatibility and contract-diff reports.
- **Stop**: do not declare BASELINE or begin provider implementation while owner/schema/error incompatibility remains.

### L1-CP01 — M01 lifecycle with fake downstream

- **Entry**: reviewed M01 contracts and deterministic fake descriptor/publish facts/revoke coordination.
- **Flow**: create source → create config → satisfy fake facts → publish → create DRAFT → preserve publication → disable → emit correlated revoke intent → fake REVOKED outcome → retain history/audit; optional archive from DISABLED.
- **Result**: version/lifecycle/idempotency/ETag/authorization/audit and intent satisfy ACs without cross-module DB access.
- **Evidence**: API/application test, M01 state assertions, sanitized audit/outbox, fake trace/correlation.
- **Stop**: no real downstream integration while lifecycle, publication, M01 atomicity or intent/outcome coordination is unstable.

## 23. Assumptions

1. Repository baseline is authoritative for implementation status only: Layer 1 is NOT_IMPLEMENTED and contract slots are DRAFT.
2. Detailed Layer 1 design supplies BR/AC semantics; the process tab supplies module/contract/checkpoint ownership.
3. Candidate age =900 seconds, idempotency retention =24 hours and page size default/max =50/200 are locked business values.
4. Credential/owner existence/status are available through public sanitizing boundaries; implementation/provider is not selected.
5. “Atomic revoke” means atomic M01 lifecycle + audit + durable intent. M03-owned REVOKED is a contract/checkpoint outcome, not a cross-DB write.
6. Current user scope defers environment/performance/broad security NFRs; that clarification must finish before plan.

## 24. Clarifications

No blocking question prevents business-logic specification. The following are explicitly delegated to Wave S2 or a later NFR pass and do not authorize implementation:

- exact L1-C01/L1-C02/management/event schemas, examples and maturity;
- final owner/name/number alignment for Problem Details and Connector Read Reference;
- acknowledgement/failure semantics governing when Disable may return success after durable revoke-intent acceptance;
- final Problem Details code/status for invalid archive token and missing referenced owner/credential;
- complete environment, performance and operational-security metrics/evidence.

## 25. Specification Risks

- **Registry drift**: repository contract registry assigns Connector Read Reference ownership differently from design/process; Wave S2 must reconcile it before BASELINE.
- **Atomicity wording**: design says reference revoke “same transaction”, conflicting with M03 ownership/no cross-DB. This spec limits M01 atomicity to lifecycle/audit/outbox intent and makes downstream outcome contractual.
- **Draft-contract risk**: implementation before convergence may duplicate DTOs or create compatibility debt.
- **Deferred-NFR risk**: planning before the explicit environment/performance/security pass leaves project gates under-specified.
- **Legacy-bytecode risk**: historical `__pycache__` exists, but no readable M01 production implementation exists; bytecode is not requirement/evidence.

## 2026-10-15 Consumer Delta — Connector Capability Policy

For new register-source, create-config-version and publish-config commands, M01 consumes the
M02-owned `ConnectorCapabilityDecisionV1` through an M01-owned protocol before adapter/provider
work. A legacy `SourceType` remains readable but is mapped to a connector key only for compatibility;
it is never sufficient authorization. Catalog-only, non-AVAILABLE, unbound or wrong-data-kind
requests fail with a stable safe business code and no partial M01 mutation. M01 still owns all source
and config state and imports no M02 domain, repository or ORM type.

## 2026-10-15 Operational Composition Delta

- Main composition supplies M01 only through its public container and ports: SQL unit of work,
  owner/credential metadata, M02 capability decisions, M03 publication facts, audit/outbox and
  concrete event publication.
- L5-M01 may invoke public M01 commands/queries but cannot import M01 repositories, ORM rows or
  domain entities. Direct M01 routes remain module-local verification surfaces, not browser API.
- Ordered Layer 1 migration and readiness evidence are required before an operational claim.

# Wave A source-management delta (2026-10-16)

M01 remains the authority for source identity, immutable configuration versions, lifecycle,
technical/business ownership and opaque credential references. Wave A creation MUST pass the M02
`CREATE_SOURCE` decision before a DRAFT is persisted. Browser projections expose validation and
discovery summaries owned by M03 plus server-authoritative `allowed_actions`; they never expose a
resolved credential, provider response body or raw source payload. The current implementation does
not yet compose the new browser write facade with M01 SQL persistence, so this delta is not PASS.

