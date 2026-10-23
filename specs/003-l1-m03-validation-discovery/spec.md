# Module Specification: L1-M03 — Connection Validation & Source Discovery

**Status**: DRAFT — contract convergence and clarification review required
**Owner**: Layer 1 / L1-M03
**Boundary**: Layer 1 — Connection Validation & Source Discovery
**Date**: 2026-10-12
**Method**: Module-first, contract-first, living specification

## 1. Module Identity

- **Module ID**: `L1-M03`
- **English name**: Connection Validation & Source Discovery
- **Vietnamese name**: Kiểm tra kết nối và khám phá cấu trúc nguồn dữ liệu
- **Canonical directory**: `specs/003-l1-m03-validation-discovery/`
- This is the sole canonical specification for L1-M03. Source types, workers, capability increments, and checkpoints do not receive separate module specifications.
- This document defines intended behavior and future evidence. It does not claim implementation, contract BASELINE, verification, or checkpoint PASS.

## 2. Purpose and Business Outcomes

L1-M03 coordinates connection validation and technical-metadata discovery for an immutable source configuration. It turns M01-owned source/config snapshots and M02-owned normalized operations into reproducible validation/discovery results, observed health, immutable manifests, version-matched publication facts, and safe read references for Layer 2.

It answers four observable questions without reading business payload: whether the configured source is technically usable; what technical structure exists inside the approved scope; whether that structure or read contract changed; and which immutable artefacts Layer 2 may use after publication.

### Business success criteria

- **SC-01**: Equal requests under the same idempotency key produce one canonical run/result; concurrent claims produce one worker-owned execution.
- **SC-02**: Healthy-source validation p95 is ≤20 seconds and baseline discovery is ≤60 seconds at the volumes in §21.
- **SC-03**: Reordering provider pages or keys 100 times produces one canonical byte sequence and one lowercase SHA-256 fingerprint.
- **SC-04**: Publication never leaves config, manifest, reference, audit, or outbox effects partially committed; replay creates no duplicate business effect.
- **SC-05**: Every public artefact, projection, audit, event, loggable result, and error contains zero raw secrets and zero business payload.
- **SC-06**: BR01–BR14 map to scenarios, ACs, contracts, expected tests, and expected evidence; no evidence is claimed to exist or pass here.

## 3. Scope

### In scope

- Request, queue, claim, cancel, complete, expire, and inspect validation runs.
- Execute seven ordered validation steps and project observed health.
- Request, queue, claim, cancel, checkpoint, resume, complete, partially complete, and expire discovery runs.
- Enforce validation-age, config/adapter snapshot, budget, and publication gates.
- Canonicalize normalized technical metadata for exactly six source types; compute deterministic fingerprints and safe diffs.
- Classify `INITIAL`, `NO_CHANGE`, `NON_BREAKING`, `BREAKING`, and `CONFIG_ONLY`.
- Own candidate manifests, immutable `SourceManifestV1`, history, current selection, and provenance.
- Own `ConnectorReadReferenceV1` issue, resolve, renew, revoke, and expiry lifecycle.
- Supply version-matched publication facts to M01 and coordinate one all-or-nothing publish outcome through public application contracts.
- Consume `ReferenceRevokeRequestedV1` idempotently and produce `ReferenceRevokeOutcomeV1`.
- Own M03 audit/outbox state, retention, reproducibility, and safe Layer 5 projections.
- Define future L1-CP03 evidence using PostgreSQL as the golden path.

### Out of scope

- Registering sources; changing endpoint, scope, owner, credential binding, or M01 lifecycle outside coordinated publication.
- Provider SDKs, adapter registry administration, provider transports, or M02 adapter implementation.
- Storing, returning, proxying, or logging raw credentials, secret URIs, tokens, private keys, or provider sessions.
- Reading business rows/documents, object/file content, REST business responses, MCP results, PDFs/documents, or samples.
- Sampling, profiling, semantic classification, glossary/tagging, parsing, normalization, quality, enrichment, Layer 2 ingestion, or Layer 5 UI implementation.
- Selecting a workflow engine, database/lock mechanism, broker, framework, SDK, file layout, or deployment topology.
- Provider-specific specifications or AI/LLM-based change classification.

## 4. Actors and Consumers

| Actor / consumer | Allowed behavior | Forbidden behavior |
| --- | --- | --- |
| `PLATFORM_ADMIN` | Start/cancel runs; publish when authorized; view sanitized evidence, health, manifests | View raw secret/business payload; bypass gates |
| `INTEGRATION_ENGINEER` | Validate/discover permitted configs; view progress/coverage/diff; publish under policy | Archive; bypass breaking acknowledgement; mutate immutable artefacts |
| `L1_WORKER` | Claim one run, perform bounded work, persist results/terminal transition | Change M01 lifecycle independently; read business payload |
| `L1-M01` | Supply sanitized source/config; consume health, publication facts, revoke outcomes | Read/write M03 repository; own manifests/references |
| `L1-M02` | Supply descriptors and normalized validation/discovery/error/cursor behavior | Own runs, manifests, publication, references |
| `LAYER2_SERVICE` | Resolve/renew references with `layer2-ingestion` audience | Use user management operations; receive secret from M03; access storage |
| `LAYER5_SERVICE` | Read safe projections and submit authorized commands | Become source of truth; receive secret/business payload |

All decisions are organization-scoped. Cross-organization access is denied without confirming that the target exists.

## 5. Responsibility and Source of Truth

L1-M03 is source of truth for `ValidationRun`, `ValidationStepResult`, `DiscoveryRun`, checkpoints/coverage, observed health, candidate manifests, canonical structure, fingerprint/change classification, `SourceManifestV1`, `ConnectorReadReferenceV1`, M03 idempotency, M03 audit/outbox, and validation/discovery publication facts.

L1-M01 remains sole owner of Logical Source, identity/type/kind, source/config lifecycle, `SourceConfigVersion`, endpoint/scope/credential binding, owners, M01 idempotency, and M01 lifecycle audit/outbox intent. L1-M02 owns descriptors, adapter capability/compatibility/resolution, provider behavior, normalized errors, technical discovery implementation, and reader capability. Layer 2 owns ingestion, business reads, raw envelopes, ingestion checkpoints, parsing, normalization, quality, classification, and enrichment.

No module imports another module's repository, ORM entity, or internal application service; writes another module's tables; uses a shared database as cross-write authority; or redefines a contract owned elsewhere.

## 6. Domain Vocabulary

- **Validation Run**: Durable attempt to prove config, secret availability, network/TLS/auth/permission/protocol readiness.
- **Validation Step Result**: Ordered, sanitized result for one validation stage.
- **Observed Health**: Time-stamped M03 observation tied to an upstream revision, not M01 lifecycle.
- **Discovery Run**: Durable enumeration of normalized metadata under snapshots, budgets, checkpoint, and coverage.
- **Candidate Manifest**: Unpublished canonical result eligible for classification/publication after all gates.
- **Source Manifest**: Immutable, versioned, published technical-structure artefact.
- **Connector Read Reference**: Immutable Layer 2 handoff binding source/config/manifest/adapter/scope/capability to a credential reference without secret material.
- **Canonical Structure**: Provider-neutral stable representation after normalization and duplicate-identity validation.
- **Structure Fingerprint**: Lowercase SHA-256 over UTF-8 canonical JSON using a named algorithm version.
- **Coverage**: Sanitized statement of completed and unresolved discovery scope.
- **Publication Fact**: Version-matched M03 fact set consumed by M01; never a repository handoff.

## 7. Module Scenarios

| ID | Priority | Observable behavior | Links |
| --- | --- | --- | --- |
| M03-MS01 | P1 | Start/replay validation and allow exactly one claim. | BR01, AC01 |
| M03-MS02 | P1 | Execute seven ordered steps; short-circuit safely and project health. | BR02–03, AC02–03/12 |
| M03-MS03 | P1 | Reject discovery when validation/snapshots are ineligible. | BR04, AC04 |
| M03-MS04 | P1 | Page/checkpoint/resume without duplicate item/page effects. | BR05, AC09 |
| M03-MS05 | P1 | Produce canonical structure/fingerprint independent of provider order. | BR06–08, AC05/14 |
| M03-MS06 | P1 | Classify initial/no-change/config-only/non-breaking/breaking. | BR09, AC06–08 |
| M03-MS07 | P1 | Publish one atomic outcome or roll back every mandatory effect. | BR10/13, AC07–10/13 |
| M03-MS08 | P1 | Issue, resolve, renew, replace, revoke, and expire references. | BR11–12, AC11–12 |
| M03-MS09 | P1 | Consume revoke intent idempotently and emit truthful outcome. | BR12–13, AC11/13 |
| M03-MS10 | P2 | Layer 5 views safe projections and allowed actions. | BR02/05/10–13, AC12 |
| M03-MS11 | P2 | Retain provenance and recompute a published fingerprint. | BR14, AC14 |
| M03-MS12 | P1 | PostgreSQL golden path crosses modules only through contracts. | BR01–14, L1-CP03 |

## 8. Business Requirements

- **L1-M03-BR01 — Create validation run.** Accept `config_version_id`, authenticated request context, and mandatory `Idempotency-Key`. The exact config is `DRAFT` or `VALIDATED`, organization-matched, and its source is not `ARCHIVED`. Before `QUEUED`, snapshot source/config revision, canonical config hash, adapter key/version/checksum, validation-policy version, budgets, and request/correlation context. Reject missing, disabled, integrity-failed, or incompatible adapter before queueing. Allow at most one non-terminal validation run per config. Equal replay/concurrent equivalent request returns one canonical result; same key/different canonical request returns 409 `L1-IDEMPOTENCY-CONFLICT` without mutation.

- **L1-M03-BR02 — Validation pipeline and observed health.** Execute exactly `CONFIG_SYNTAX`, `SECRET_RESOLUTION`, `DNS_NETWORK`, `TLS_HANDSHAKE`, `AUTHENTICATION`, `AUTHORIZATION`, `PROTOCOL_CAPABILITY` in order. Record name/order/status/start/end, applicable attempt summary, sanitized evidence, and nullable error code. Failure makes later steps `SKIPPED`; cleanup is not a step. Success requires all seven `PASSED`. Map `RUNNING→CHECKING`; success→`HEALTHY`; minimum probe plus transient degradation→`DEGRADED` with a warning; DNS/network→`UNREACHABLE`; rejected credential→`AUTH_FAILED`; metadata privilege→`PERMISSION_DENIED`; certificate/hostname→`TLS_FAILED`; config/protocol mismatch→`MISCONFIGURED`; quota→`RATE_LIMITED`; unclassified internal failure→`UNKNOWN` plus alert. Health includes time/upstream revision and never changes M01 lifecycle.

- **L1-M03-BR03 — Bounded sanitized evidence.** Evidence may contain operation name, safe provider status/code, negotiated version, capability/permission names, latency, warning code, attempt summary, and sanitized native-error fingerprint. Exclude credential material/locator, Authorization/cookie, full DSN, stack trace, raw body, business row/document/file content, PDF/document content, and MCP output. Each `evidence_json` is ≤32 KiB after sanitization; oversized evidence records `truncated=true` and `original_size` without forbidden content.

- **L1-M03-BR04 — Create discovery run.** Queue only when latest validation for the exact config is `SUCCEEDED` and age ≤900 seconds. Snapshot config hash, validation run ID, adapter key/version/checksum, discovery-policy version, and budgets. Changed config hash or adapter version/checksum before execution makes the run `EXPIRED`; archived source or disabled/integrity-failed adapter creates nothing. Allow at most one non-terminal discovery run per config. Stale validation returns 409 `L1-VALIDATION-STALE` with no queue.

- **L1-M03-BR05 — Discovery, checkpoint, coverage, partial result.** Consume only M02-normalized metadata. Persist checkpoint after every accepted page and replay duplicate pages without duplicate items/effects. `PARTIAL` resumes under the same run with a new attempt only while config hash and adapter snapshot remain identical; otherwise expire the old run and require a new one. Exhausted budget, sustained rate limit, expired cursor, or partial-scope permission denial produces `PARTIAL` with sanitized coverage/unresolved scopes. `PARTIAL` never creates current manifest or passes publication. Terminal runs never return to `RUNNING`.

- **L1-M03-BR06 — Canonical Source Manifest.** `SourceManifestV1` contains contract version `1.0`, manifest/source/organization IDs, source type, config ID/number, monotonically increasing manifest version, adapter key/version/checksum, sanitized scope, capabilities, protocol revision, generation time, discovery run, canonical structures, config hash, fingerprint/algorithm version, discovery-policy version, change type, provenance, and `CURRENT|SUPERSEDED`. Arrays are stable ordered; meaningful nulls are represented consistently. Published content/version is immutable; supersession changes only permitted lifecycle metadata.

- **L1-M03-BR07 — Canonicalization and fingerprint.** Use Unicode NFC, LF where applicable, deterministic UTF-8 byte ordering for object keys, canonical JSON numbers, stable identity sorting for structural arrays, UTC datetimes, and an allowlist excluding volatile fields. Exclude manifest/run IDs, generation/discovery time, latency, health, warning order, and execution-only fields. Baseline is lowercase SHA-256 over UTF-8 canonical representation named `sha256-canonical-json-v1`. Equal config/adapter/technical structure yields identical bytes/hash regardless of locale, timezone, time, or page/key order.

- **L1-M03-BR08 — Fingerprint fields by source type.** PostgreSQL includes qualified schema/relation identity, kind, ordered columns with native type/nullability/default, constraints, indexes, comment hash; MongoDB includes collection/view, options, declared validator, indexes without document inference; S3/Drive includes scoped object/file identity, size, version/ETag/checksum, MIME, and modified time only when content version is absent; REST includes normalized server/path/method/operation/schema/security without business invocation; MCP includes revision, capabilities, and resource/template/tool/prompt identities/schemas without `resources/read` or `tools/call`.

- **L1-M03-BR09 — Change classification.** `INITIAL` is first manifest. `NO_CHANGE` requires identical structure and config hash and creates no manifest/reference. `CONFIG_ONLY` requires identical structure but changed config/read-contract facts and creates new versions. `NON_BREAKING` includes compatible additions; `BREAKING` includes removed/identity-changed assets, incompatible type, nullable→required, removed unique/required constraint, removed REST operation/required response, or incompatible MCP schema. Never infer rename without stable provider identity; otherwise remove+add is `BREAKING`. Comment/description-only changes are `INFORMATIONAL` diff entries and map overall to `NON_BREAKING` if no stronger change exists.

- **L1-M03-BR10 — Publication and atomic cutover.** Accept exact candidate/config, request context, mandatory idempotency key, and breaking acknowledgement. Immediately revalidate source/config lifecycle, exact validation/discovery success, snapshots, adapter status/integrity, candidate age ≤900 seconds, authorization, and `acknowledge_breaking_change=true` for `BREAKING`. New publication allocates next manifest version, supersedes old current manifest, revokes old active reference, creates one active reference bound to exact snapshots, coordinates M01 config publication, and records audit/outbox as one all-or-nothing outcome through public contracts. No direct cross-module repository write. Any mandatory failure rolls back all; replay creates no duplicates. `NO_CHANGE` creates no new artefact; `CONFIG_ONLY` does.

- **L1-M03-BR11 — Connector Read Reference lifecycle.** `ConnectorReadReferenceV1` version `1.0` contains UUIDv7 reference ID, source/organization/config IDs, manifest ID/version, adapter key/version/checksum, sanitized public connection config/scope, `credential_ref_id`, nullable `tls_profile_ref_id`, Layer 2 capability subset, issue/expiry time, `ACTIVE|REVOKED|EXPIRED`, and revoke reason/time. It contains no secret, token, password, private key, secret URI, provider response, or business payload. TTL is 24 hours. Only `ACTIVE→REVOKED|EXPIRED`; renew creates a new reference and requires active source, published config, current manifest, valid adapter snapshot, and correct Layer 2 audience.

- **L1-M03-BR12 — Resolve, renew, revoke, and M01 revoke intent.** Resolve is limited to `LAYER2_SERVICE` with `layer2-ingestion` audience and returns sanitized config/scope, adapter snapshot, capabilities, and `credential_ref_id`, never secret. Revoked/expired returns 410 with the specific code. Audit resolve without business request payload. Consume `ReferenceRevokeRequestedV1` idempotently by `intent_id`: disabled/archived source revokes all affected active references; superseded config revokes old-config references; null config ID means all active references for the source/reason. `ACCEPTED` means durable receipt; `REVOKED` only after none remain active; `FAILED` has safe code. Duplicate delivery creates no duplicate transition/outcome.

- **L1-M03-BR13 — Event contracts and exactly-once effect.** Emit exactly `layer1.connection.validation-completed.v1`, `layer1.source.discovery-completed.v1`, `layer1.source-manifest.published.v1`, `layer1.source-manifest.change-detected.v1`, `layer1.connector-read-reference.revoked.v1`, and `layer1.source.status-changed.v1`. Envelope includes event ID/type/version/time, producer, organization, aggregate ID/version, correlation ID, optional causation ID, and payload reference or sanitized summary; no secret/business data. Transport may redeliver; consumers deduplicate by event ID and aggregate version. One canonical outbox record exists per aggregate/version/type. `NO_CHANGE` emits discovery-completed but not manifest-published; change-detected emits for `INITIAL|NON_BREAKING|BREAKING|CONFIG_ONLY`. Status-changed reports M03-owned observed status, not M01 lifecycle.

- **L1-M03-BR14 — Retention and reproducibility.** Retain manifests, config references, audit, and publication events for the thesis-system lifetime; step evidence 90 days; sanitized run summary long-term. Retain config hash, adapter checksum, algorithm/policy versions, run/candidate provenance, and evidence linkage. While evidence is retained, recomputation must match. Cleanup deletes only expired evidence, records retention audit, and preserves referential integrity/explainability.

## 9. Domain Invariants

1. Terminal runs never return to `RUNNING`.
2. A config has at most one non-terminal validation and one non-terminal discovery run.
3. A source has at most one `CURRENT` manifest; manifest versions increase monotonically.
4. Publication cannot use a candidate/fact from another config/source/organization.
5. A new reference never targets a superseded manifest.
6. Revoked/expired references never return active; renewal creates a new ID.
7. Archived sources create no new run/publication/renewal.
8. `PARTIAL` never publishes; `NO_CHANGE` never increments version; `CONFIG_ONLY` does.
9. Run snapshots are immutable after queueing; native provider objects never become public contracts.
10. Layer 1 validation/discovery never reads business payload.

## 10. State and Lifecycle Rules

| Model | States | Allowed transitions |
| --- | --- | --- |
| Validation Run | `QUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `CANCELLED`, `EXPIRED` | `QUEUED→RUNNING|CANCELLED|EXPIRED`; `RUNNING→SUCCEEDED|FAILED|CANCELLED|EXPIRED` |
| Discovery Run | `QUEUED`, `RUNNING`, `SUCCEEDED`, `PARTIAL`, `FAILED`, `CANCELLED`, `EXPIRED` | `QUEUED→RUNNING|CANCELLED|EXPIRED`; `RUNNING→SUCCEEDED|PARTIAL|FAILED|CANCELLED|EXPIRED`; eligible `PARTIAL` resumes as a new attempt on the same run |
| Validation Step | `PENDING`, `RUNNING`, `PASSED`, `FAILED`, `SKIPPED` | ordered start; one terminal result per run/step/attempt |
| Manifest | `CURRENT`, `SUPERSEDED` | `CURRENT→SUPERSEDED` only |
| Read Reference | `ACTIVE`, `REVOKED`, `EXPIRED` | `ACTIVE→REVOKED|EXPIRED` only |
| Health | `UNKNOWN`, `CHECKING`, `HEALTHY`, `DEGRADED`, `UNREACHABLE`, `AUTH_FAILED`, `PERMISSION_DENIED`, `TLS_FAILED`, `MISCONFIGURED`, `RATE_LIMITED` | newer time-stamped observation; not lifecycle |
| Change | `INITIAL`, `NO_CHANGE`, `NON_BREAKING`, `BREAKING`, `CONFIG_ONLY` | classification result, not lifecycle |

Concurrent cancel/complete resolves to the first valid terminal transition; the loser observes it and performs no additional effect.

## 11. Validation Pipeline

| Order | Step | Pass condition | Failure consequence |
| --- | --- | --- | --- |
| 1 | `CONFIG_SYNTAX` | immutable snapshot and policy-valid structure | `MISCONFIGURED`; later skipped |
| 2 | `SECRET_RESOLUTION` | reference exists with required fields | safe config/auth failure; no locator |
| 3 | `DNS_NETWORK` | egress passes before/after resolution and bounded connect succeeds | unreachable/rate/timeout mapping |
| 4 | `TLS_HANDSHAKE` | CA/hostname/profile verified | `TLS_FAILED`; credential not sent |
| 5 | `AUTHENTICATION` | credential accepted | `AUTH_FAILED` |
| 6 | `AUTHORIZATION` | minimum read-only metadata operation allowed | `PERMISSION_DENIED` |
| 7 | `PROTOCOL_CAPABILITY` | required revision/capability supported | `MISCONFIGURED` |

Only `TIMEOUT`, `CONNECTION_RESET`, `DNS_TEMPORARY`, `HTTP_429`, `HTTP_5XX`, or equivalent temporary-unavailable are retryable. Authentication, authorization, TLS, invalid config, unsupported protocol, adapter disabled/integrity failure, and missing acknowledgement are not auto-retried. Retry stays within immutable deadline/budget and retains safe `Retry-After`.

## 12. Discovery and Partial/Resume Semantics

M03 accepts strict `TechnicalDiscoveryV1` candidate pages only after contract convergence. It verifies source/config/run/adapter binding, page size, cursor integrity, duplicate identity, and ordering metadata before accepting a checkpoint. Identical replay is a no-op; same page identity with different canonical content fails safely and prevents publication.

Coverage records completed/unresolved scope, accepted item/page counts, warnings, last safe checkpoint, and partial reason without provider tokens or sensitive locators. Resume preserves original budgets/policy/config/adapter snapshot and adds attempt evidence. An expired cursor results in `PARTIAL` or `EXPIRED`; M03 never silently restarts and merges ambiguous results.

## 13. Manifest and Canonicalization Rules

Canonical data validates unique stable identity per structural kind. Duplicate identity makes the candidate invalid/non-publishable. The form contains allowlisted technical fields, meaningful explicit nulls, normalized timestamps, and stable arrays. Manifest JSON ≤10 MiB may be inline; above that, use an immutable public artefact abstraction with URI/checksum and identical contract semantics. The URI is never a secret locator.

Provenance identifies source/config/hash, adapter/checksum, run/attempt, validation/discovery policy, algorithm, scope, and external artefact checksum where present. It never embeds retention- or sanitization-violating evidence.

## 14. Change Classification

Classification compares the candidate with current manifest and read-contract facts. Safe diff entries include stable path, operation, compatibility severity, old/new technical summaries, and provenance pointer; exclude values, bodies, secrets, and internal locators.

Precedence is `BREAKING` over `NON_BREAKING` over `CONFIG_ONLY` over `NO_CHANGE`; `INITIAL` applies only without a current manifest. Informational comment/description changes map overall to `NON_BREAKING` if alone. A config/read-contract change plus structural break remains `BREAKING`.

## 15. Publication Coordination

The user observes one publish command and authoritative receipt. M01 owns config transition; M03 owns candidate, manifest/reference creation. Coordination uses reviewed public application contracts and one atomic business outcome. Success receipt includes source/config/manifest/reference/event IDs, version, fingerprint, change type, time, and correlation ID. Lost response is recovered by same-key replay.

The minimum M03 fact identifies source/organization/config, validation/discovery runs/results, candidate ID/age/status, config hash, fingerprint/algorithm, change type, adapter snapshot/status, policy version, and breaking acknowledgement requirement/satisfaction. It must replace or version-extend the current insufficient `PublishFact`; silent change is forbidden.

## 16. Read Reference Lifecycle

Resolve/renew re-checks organization, identity/audience, state, expiry, source lifecycle, config publication, manifest currency, adapter integrity/status, and capability subset. Resolution returns `credential_ref_id`; Layer 2 resolves material directly with workload identity. M03 never proxies it.

Replacement publication revokes the former reference within the same outcome. Direct revoke and M01 intent are idempotent. Concurrent renew/revoke cannot leave two usable replacements: committed revoke wins; renew with changed preconditions fails without active reference.

## 17. Public Contracts and Compatibility

All new/expanded M03 contracts are **DRAFT** until convergence. Version literals use `1.0`; patch/minor changes preserve meaning and optional-field compatibility, while requiredness/removal/semantic/state/error changes require a new major version and migration note.

| Contract | Owner / producer | Consumers | Purpose | Prohibited content/use | Compatibility |
| --- | --- | --- | --- | --- | --- |
| `ValidationResultV1` | M03 | M01, L5 | Run outcome/snapshot/provenance | raw error/secret/provider object | strict 1.0; optional additions only |
| `ValidationStepResultV1` | M03 | L5/audit | Ordered safe evidence | stack/body/credential | bounded evidence; stable enum |
| `DiscoveryResultV1` | M03 | M01, L5 | status, coverage, checkpoint, candidate | raw cursor/provider payload | terminal semantics stable |
| `ObservedHealthV1` | M03 | M01 projection, L5 | time-stamped health/revision | M01 lifecycle mutation | reviewed unknown handling |
| `SourceManifestV1` | M03 | Layer 2, L5 | immutable canonical structure/provenance | secret/business payload | breaking semantics → major |
| `ConnectorReadReferenceV1` | M03 lifecycle; M02 reader capability | Layer 2, M01 revoke coordination, L5 | exact safe handoff | secret/secret URI/provider session | joint lifecycle/capability tests |
| `M03PublicationFactV1` | M03 | M01 | exact candidate/change/provenance gate | repository access | reviewed successor/extension |
| `ReferenceRevokeOutcomeV1` | M03 | M01 | correlated revoke result | false completion before effect | correlation fields need review |
| Six M03 event v1 contracts | M03 | Layer 2/L5/audit | versioned notifications | secret/business data; exactly-once transport claim | aggregate ordering + dedupe |
| Management projections | M03 | L5 | run/health/change/manifest/reference/actions | authoritative copy; secret locator | versioned/paged/sanitized |
| `SourceRegistrationV1`, `SourceConfigVersionV1`, `ReferenceRevokeRequestedV1` | M01 | M03 | upstream source/config/revoke facts | redefinition/M01 state write | consume reviewed schema |
| `AdapterDescriptorV1`, `TechnicalValidationV1`, `TechnicalDiscoveryV1`, normalized error/cursor | M02 semantics/producer; C05 consumer ownership M03 | M03 | neutral technical operations | SDK/native object/payload | C05 converges first |
| `ProblemDetailsV1` | Layer 1 API owner | clients/L5 | safe public errors | stack/raw response/secret | reviewed catalog versioning |

## 18. Management Behavior

Versioned behavior supports request/get/cancel validation and ordered steps; request/get/cancel/resume discovery with progress/coverage/checkpoint; publish with acknowledgement; current/historical manifest and safe diff; health; safe reference status; allowed actions and blocked-publication reasons. Long-running commands return an accepted resource/status reference and do not hold a request open for provider work.

Layer 5 can display run history, step timing/status/evidence, health time, discovery progress/coverage/unresolved scope, candidate type, structural diff, manifest history, adapter/config/policy provenance, allowed `validate|discover|cancel|publish`, acknowledgement requirement, and reference state. It cannot view raw credential, secret URI, business payload, or authoritative internal state.

## 19. Error Behavior

Every public failure uses reviewed `ProblemDetailsV1` or its versioned successor, includes safe request/correlation context, states retryability, and mutates nothing unless explicitly noted.

| Code | Trigger | HTTP/category | Retry / mutation |
| --- | --- | --- | --- |
| `L1-SOURCE-ARCHIVED` | work on archived source | 409/state | none |
| `L1-IDEMPOTENCY-CONFLICT` | same key/different request | 409/conflict | new key after review; none |
| `L1-ADAPTER-NOT-FOUND` | exact adapter absent | 409/unsupported | registry change; none |
| `L1-ADAPTER-DISABLED` | disabled adapter | 409/unsupported | enable/new config; none |
| `L1-ADAPTER-INTEGRITY-FAILED` | checksum mismatch | 409/integrity | no auto retry; none |
| `L1-CONNECTION-TIMEOUT` | bounded deadline | 504/timeout | within budget; run evidence only |
| `L1-SOURCE-UNREACHABLE` | DNS/network failure | 503/network | transient policy; health/run update |
| `L1-TLS-VALIDATION-FAILED` | CA/hostname/profile failure | 422/TLS | no auto retry; health/run update |
| `L1-AUTHENTICATION-FAILED` | credential rejected | 401/auth | no auto retry; health/run update |
| `L1-DISCOVERY-PERMISSION-DENIED` | metadata privilege missing | 403/authorization | no auto retry; run/coverage only |
| `L1-RATE-LIMITED` | provider quota | 429/rate | bounded Retry-After; checkpoint retained |
| `L1-PROTOCOL-VERSION-UNSUPPORTED` | revision/capability mismatch | 422/protocol | no retry |
| `L1-VALIDATION-STALE` | validation >900 seconds | 409/precondition | validate again; no run |
| `L1-PUBLISH-PRECONDITION-FAILED` | publish gate fails | 409/precondition | after facts change; no cutover |
| `L1-BREAKING-CHANGE-NOT-ACKNOWLEDGED` | acknowledgement absent | 409/precondition | explicit retry; none |
| `L1-READ-REFERENCE-REVOKED` | resolve revoked | 410/state | new reference; audit only |
| `L1-READ-REFERENCE-EXPIRED` | resolve expired | 410/state | renew if eligible; expiry/audit allowed |
| `L1-RUN-ACTIVE-CONFLICT` | different request conflicts with active run | 409/concurrency | after terminal; none |
| `L1-RUN-CANCEL-CONFLICT` | cancel targets terminal/other run | 409/concurrency | observe canonical state |
| `L1-CANDIDATE-STALE` | age/snapshot invalid | 409/precondition | rediscover; no cutover |
| `L1-READ-REFERENCE-RENEW-PRECONDITION-FAILED` | invalid lifecycle/snapshot/audience | 409/precondition | after valid publication |
| `L1-INTERNAL` | unclassified failure | 500/internal | safe `incident_id`; policy-dependent |

New codes remain DRAFT until Layer 1 error-catalog compatibility is reviewed.

## 20. Security and Failure Model

- TLS verification is mandatory outside local-test; credentials are never sent before verified TLS.
- Secret material exists only in secret manager and operation-scoped memory; M03 persists references/sanitized facts only.
- Egress applies before/after DNS; organization, identity, role, and audience are verified at every boundary.
- Discovery uses metadata/read-only credentials; audits show no prohibited business read/write.
- Side-effect commands require idempotency keys retained 24 hours. Equal replay returns canonical result; changed request conflicts.
- One worker claims `QUEUED→RUNNING`. Execution/transport may be at-least-once; transitions/consumers deliver exactly-once effects.
- Crash recovery creates no duplicate run/manifest/reference/event. Mandatory publication failure rolls back the outcome.
- Logs sanitize before sink; cross-org denial hides existence; audit is append-only and queryable by source/actor/action/time.

## 21. Non-functional Requirements

| Area | Verifiable outcome | Expected verification |
| --- | --- | --- |
| Security/privacy | Zero secret/business payload across DB/backup/artefacts/events/audit/log/trace/snapshot; TLS/egress fail closed | canary scan, prohibited-operation and tenant/audience tests |
| Validation performance | healthy-source p95 ≤20s in documented reference environment | latency report |
| Discovery performance | ≤60s for 100 SQL relations, 100 Mongo collections, 1,000 object/file entries, 200 OpenAPI operations, or 200 MCP descriptors | per-source benchmark |
| Payload/manifest limits | API payload ≤1 MiB; manifest JSON ≤10 MiB or immutable URI/checksum | boundary/oversize tests |
| Pagination/memory | page ≤1,000; no all-pages-in-memory requirement | resource/page test |
| Reliability | one publication commit; no duplicate effect; restore preserves referential integrity | fault/restore report |
| Delivery semantics | at-least-once execution/transport with exactly-once effect; no exactly-once transport claim | replay/dedupe tests |
| Observability | correlation/request/trace/source/config/run/adapter IDs; run/duration/error/change/resolve/queue/outbox metrics; no display-name label | telemetry/cardinality test |
| Maintainability | domain/application use public ports/contracts, not provider SDK/framework; breaking contract uses major/migration | architecture/compatibility tests |
| Test depth | domain/application unit coverage target ≥90%; every requirement linked; no skip/xfail/placeholder pass claim | coverage/traceability report |

## 22. Edge and Failure Cases

| Case | Expected result/error | Mutation | Audit/evidence | Retry | Link |
| --- | --- | --- | --- | --- | --- |
| Source archived while queued | run `EXPIRED`; no provider call | terminal run only | lifecycle revision/reason | prohibited | BR01/04, AC01/04 |
| Config changes after queue | run `EXPIRED` | terminal run only | old/new hash | new run after validation | BR04/05, AC04 |
| Adapter disabled before discovery/publish | reject/expire | no artefact/cutover | snapshot/status | eligible adapter/config | BR04/10, AC08 |
| Adapter checksum changes between attempts | old run `EXPIRED` | no publication | checksum comparison | new run | BR04/05, AC14 |
| Validation crosses 900s | 409 stale; no queue | none | request age | validate again | BR04, AC04 |
| Duplicate same key/payload | canonical result | no new effect | replay decision | safe | BR01/10, AC01/10 |
| Same key/different payload | 409 conflict | none | safe hash conflict | new key | BR01/10, AC01 |
| Two workers claim | one wins | one transition | claim records | loser no effect | BR01/05, AC01 |
| Worker dies before terminal persist | controlled recovery, no duplicate | recovery evidence | attempt/trace | bounded | BR05/13, AC01/13 |
| Cancel/complete race | one terminal result | one transition | race outcome | loser observes | BR01/05, AC01 |
| Repeated page | identical no-op; changed fails | no duplicate | page fingerprint | safe replay | BR05, AC09 |
| Cursor expired | `PARTIAL`/`EXPIRED`; no silent merge | checkpoint retained | expiry/coverage | deterministic only | BR05, AC09 |
| One scope denied | `PARTIAL`, unresolved | no manifest | permission/coverage | after fix | BR05, AC03/09 |
| Candidate >10 MiB | immutable artefact or resource failure | no partial publish | size/checksum | supported path | BR06, AC14 |
| Duplicate canonical identity | invalid/non-publishable | no manifest | duplicate paths | correct source | BR06–08, AC05 |
| Provider order unstable | stable bytes/hash | candidate only | determinism report | safe rerun | BR07, AC05 |
| New config, same structure | `CONFIG_ONLY`; new artefacts on publish | atomic cutover | config/read diff | idempotent | BR09/10, AC06/07 |
| Comment-only change | informational diff; `NON_BREAKING` | eligible candidate | path/provenance | normal | BR09, AC07 |
| Suspected rename without stable ID | remove+add; `BREAKING` | candidate only | diff | acknowledge/correct | BR09, AC08 |
| Breaking publish lacks acknowledgement | 409 | none | rejected gate | explicit flag | BR10, AC08 |
| Fact belongs to other config | 409 precondition | none | IDs | correct config | BR10, AC10 |
| Candidate older than 900s | 409 stale | none | age | rediscover | BR10, AC10 |
| Mandatory effect fails | rollback all | none committed | fault trace | same key | BR10/13, AC10 |
| Response lost after commit | same receipt | no new effect | receipt/counts | same key | BR10, AC10/13 |
| Resolve at expiry | 410 expired | expiry/audit only | clock/state | renew if eligible | BR11/12, AC11 |
| Renew concurrent with revoke | revoke wins; no usable new ref | at most revoke | concurrency trace | new publication | BR11/12, AC11 |
| Duplicate revoke intent | same outcome | no new effect | intent dedupe | safe | BR12/13, AC11/13 |
| Null config ID revoke | revoke all active source refs | affected refs | sanitized count | idempotent | BR12, AC11 |
| Cross-org read/resolve | deny without existence leak | none | safe denial | valid tenant | BR11/12, AC12 |
| Native exception contains secret | sanitize/internal; never persist | safe result only | zero scan | safe category | BR03, AC12 |
| Unclassified internal failure | `UNKNOWN`, safe error, alert | run/health only | incident/alert | manual policy | BR02/03, AC02/12 |
| Cleanup with referenced summary | delete expired detail only | retention audit | integrity report | after gate | BR14, AC14 |

## 23. Acceptance Criteria

| ID | Given / When / Then | BR links | Expected test | Expected future evidence |
| --- | --- | --- | --- | --- |
| L1-M03-AC01 | **Given** `QUEUED`; **when** workers claim and duplicates arrive; **then** one reaches `RUNNING`, success reaches `SUCCEEDED` once, terminal states never change, and duplicates rerun no effect. | BR01/05/13 | state/concurrency/fault | claim/transition/effect counts |
| L1-M03-AC02 | **Given** TLS fails; **when** validation runs; **then** first three steps pass, TLS fails, later three skip, health is `TLS_FAILED`, and credential is not sent. | BR02/03 | pipeline/security integration | steps/provider/secret audit |
| L1-M03-AC03 | **Given** PostgreSQL connects but lacks scoped metadata permission; **when** validation runs; **then** it fails, health is `PERMISSION_DENIED`, error is `L1-DISCOVERY-PERMISSION-DENIED`, and no discovery is auto-created. | BR02–04 | adapter-boundary integration | error/no-run assertions |
| L1-M03-AC04 | **Given** validation succeeded over 900 seconds ago; **when** discovery is requested; **then** 409 stale returns and nothing queues. | BR04 | clock-boundary test | age/no-mutation report |
| L1-M03-AC05 | **Given** equal metadata in varied order; **when** canonicalized 100 times; **then** bytes/hash match and a failure records its property seed. | BR06–08 | property-based | seed/bytes/hash report |
| L1-M03-AC06 | **Given** current v7 and equal config hash/fingerprint; **when** discovery succeeds; **then** `NO_CHANGE`, current remains v7, no new manifest/reference, discovery-completed emits, manifest-published does not. | BR06/09/10/13 | domain/publication integration | state/event counts |
| L1-M03-AC07 | **Given** nullable `public.customers.loyalty_tier` is added; **when** discovery/publish completes; **then** `NON_BREAKING`, manifest v8/new active reference, added-path event, and old artefacts superseded/revoked. | BR08–11/13 | golden path | manifest/diff/reference/events |
| L1-M03-AC08 | **Given** `customer_id` is removed; **when** discovery/publish runs; **then** candidate is `BREAKING`; missing acknowledgement returns 409 preserving current artefacts; valid acknowledgement still faces remaining gates. | BR09/10/13 | classification/API integration | diff/gate/state |
| L1-M03-AC09 | **Given** Drive rate-limits before final page and budget expires; **when** discovery ends; **then** `PARTIAL`, checkpoint/coverage persist, current artefacts remain, and manifest-published is absent. | BR05/08/10/13 | paging/fault | checkpoint/coverage/event absence |
| L1-M03-AC10 | **Given** a required publication effect fails; **when** publish runs; **then** config/manifest/reference/audit/outbox roll back, old artefacts remain, and same-key retry creates one publication. | BR10/13 | fault/idempotency | rollback/count/receipt |
| L1-M03-AC11 | **Given** config v3 is replaced by v4; **when** commit completes; **then** v3 reference is revoked/410 and v4 reference is active and binds exact snapshots. | BR10–12 | lifecycle/concurrency | timeline/resolve responses |
| L1-M03-AC12 | **Given** OAuth refresh token; **when** all public/persisted representations are inspected; **then** no token/client secret/raw credential exists; only permitted references/safe metadata appear. | BR03/06/11–13 | schema negative/security | zero-occurrence scan |
| L1-M03-AC13 | **Given** dispatcher crashes after publish before sent marking; **when** dispatch repeats; **then** same event may redeliver, consumer effect is not duplicated, and one canonical outbox row exists. | BR10/13 | outbox/consumer fault | dispatch/outbox/effect counts |
| L1-M03-AC14 | **Given** a published manifest; **when** provenance/evidence are recomputed; **then** config hash, adapter checksum, algorithm/policy versions, run evidence are identifiable and the fingerprint matches. | BR06–08/14 | reproducibility/retention | provenance/recompute report |

No acceptance criterion is claimed implemented or passed.

## 24. Traceability

| BR | Scenario | AC | Contract(s) | Expected test/evidence |
| --- | --- | --- | --- | --- |
| BR01 | MS01 | AC01 | ValidationResultV1, management command | state/concurrency; claim/replay matrix |
| BR02 | MS02 | AC02/03 | StepResult, ObservedHealth | pipeline; steps/health snapshot |
| BR03 | MS02/10 | AC02/12 | results/problem/events | security; secret scan |
| BR04 | MS03 | AC04 | M01 config, descriptor, DiscoveryResult | clock gate; no-queue report |
| BR05 | MS04 | AC01/09 | discovery/cursor/result | paging/fault; coverage report |
| BR06 | MS05 | AC05/06/14 | SourceManifestV1 | canonical/recompute bundle |
| BR07 | MS05 | AC05/14 | SourceManifestV1 | property hash report |
| BR08 | MS05 | AC03/05/07/09 | C05/manifest | six-source prohibited-read matrix |
| BR09 | MS06 | AC06–08 | manifest/change event | classification matrix |
| BR10 | MS07 | AC06–11/13 | publication fact/manifest/reference/events | fault/idempotency receipt |
| BR11 | MS08 | AC11/12 | read reference | lifecycle/security timeline |
| BR12 | MS08/09 | AC11/12 | revoke request/outcome/reference | auth/concurrency trace |
| BR13 | MS07/09/10 | AC06–13 | six event contracts | schema/outbox/dedupe |
| BR14 | MS11 | AC14 | manifest/provenance/audit | retention/recompute bundle |

## 25. Expected Acceptance Evidence

Future evidence: contract compatibility/schema/example reports; run/step snapshots; manifest/reference/event samples; deterministic fingerprint property report; provider prohibited-read audits; secret scan; authorization/tenant/audience report; atomic rollback/outbox-dedupe reports; correlation trace; authoritative state assertions; cleanup/recompute and latency/resource/oversize reports; backup/restore integrity; dependency/import report; and BR→scenario→AC→contract→test→evidence matrix.

This DRAFT claims none exists or passes.

## 26. L1-CP03 Acceptance Checkpoint

**Name**: L1-CP03 — PostgreSQL full Layer 1
**Status**: DRAFT / NOT RUN / NOT PASS

**Preconditions**: M01 contracts reviewed; M02 core/PostgreSQL conformance ready while current CP02 status remains disclosed; manifest/reference/publication/event contracts converged; M03 AC/security gates ready.

**Flow**: create source/config → validate → discover → canonicalize → fingerprint/classify → publish → create manifest/reference/outbox → Layer 2 stub resolves reference.

**Assertions**: modules communicate only through contracts; no business record is read; exact snapshots are used; publication has no half-state/duplicates; no secret appears; Layer 2 resolves without receiving raw secret from M03.

**Future evidence**: compatibility report; run snapshots; artefact/event samples; deterministic fingerprint and prohibited-read reports; secret scan; fault report; correlation trace; state assertions; BR/AC/test/evidence matrix.

1. **Contract checkpoint**: owner/consumer/version/examples/error/compatibility reviewed.
2. **Domain/application checkpoint**: state, idempotency, classification, retention, atomic-outcome tests later pass.
3. **Adapter/surface checkpoint**: PostgreSQL conformance and M03 boundaries interoperate without internal imports.
4. **Verification checkpoint**: reproducible bundle supplies every evidence item; manual demo alone is insufficient.

## 27. Assumptions

1. Validation and candidate maximum age =900 seconds.
2. Read-reference TTL =24 hours; idempotency retention =24 hours; detailed evidence retention =90 days.
3. Fingerprint baseline =`sha256-canonical-json-v1`.
4. Source types remain exactly POSTGRESQL, MONGODB, S3_COMPATIBLE, GOOGLE_DRIVE, REST_OPENAPI, MCP_SERVER.
5. PostgreSQL is CP03 golden path; other adapters do not change M03 ownership.
6. M02 normalizes provider differences; M03 never consumes SDK/native objects.
7. Layer 2 resolves raw secret with workload identity; M03 never proxies it.
8. Rename is not inferred without stable provider identity.
9. Comment/description-only difference is informational with overall `NON_BREAKING`.
10. Google Docs design/process define architecture/process; repository state controls maturity claims.

## 28. Clarifications

No unresolved clarification marker remains. Sources provide reasonable specification-level defaults. Contract shape/maturity work below is a convergence obligation, not permission to invent implementation details.

## 29. Current Repository Compatibility Gaps

### 29.1 2026-10-15 consumer delta — data kind and eligibility

M03 accepts only `NOSQL` and `UNSTRUCTURED_FILE` pipeline data kinds. Asset eligibility is exactly
`ELIGIBLE`, `NEEDS_REVIEW` or `OUT_OF_SCOPE`. File structure that metadata cannot establish safely
defaults to NEEDS_REVIEW and cannot publish. Authorized review decisions record actor, reason,
timestamp and audit evidence. Manifest publication rejects every non-ELIGIBLE asset. The new
`AssetEligibilityDecisionV1` is DRAFT and additive; existing manifest v1 history is not silently
reinterpreted.

1. **M02 exists with limited maturity.** Its spec/contracts/module-local code exist and the registry records business-logic baseline, but L1-C05 remains `DRAFT CONSUMER CANDIDATE` and CP02 is not PASS. M03 implementation remains gated on C05 consumer convergence, PostgreSQL conformance, and operational evidence.
2. **Manifest/reference contracts are incomplete.** `SourceManifestV1` is a DRAFT registry entry. M02 `ReferenceBindingV1` covers capability binding, not the full M03 lifecycle/public shape.
3. **M01 `PublishFact` is insufficient.** It lacks candidate ID/status, organization, config hash, fingerprint/algorithm, change type, adapter snapshot/status, policy version, and acknowledgement semantics.
4. **M01 publish is a separate commit.** Current command changes config lifecycle and M01 audit/outbox without M03 manifest/reference participation. Convergence must define the atomic public application outcome without cross-repository writes.
5. **Health is not versioned publicly.** M01 has an internal health projection path but no reviewed `ObservedHealthV1` with upstream revision/time.
6. **`ReferenceRevokeOutcomeV1` is too narrow.** It lacks organization, config, affected reference identifiers/count, and aggregate version needed for complete M03 correlation.
7. **Error catalog is M01-shaped.** `ProblemDetailsV1.error_code` accepts `SourceRegistryErrorCode`; M03 codes require a reviewed successor/extension.
8. **M02 C05 needs consumer review.** Current candidate has bound items/order/cursor, but coverage, partial/resume, duplicate-page identity, size, cursor persistence, and canonical-field sufficiency need M03 acceptance.
9. **Global composition is disabled.** `LAYER1_IMPLEMENTED = False`; M02 composition is module-local. This spec does not authorize activation.
10. **Checkpoint maturity is incomplete.** Repository records CP00 pass, CP01 business logic with environment proof pending, CP02 DRAFT/business-logic-only, CP03 DRAFT/not implemented.
11. **Contract README is stale.** It still says DRAFT/NOT_IMPLEMENTED although reviewed M01 models exist; reconciliation is outside this specify-only change.

## 30. Specification Risks

| Risk | Impact | Mitigation before implementation claim |
| --- | --- | --- |
| Publication coordination not converged | half-state or cross-module write | converge public outcome and fault tests |
| C05 differs from checkpoint needs | duplicate/omitted structure | consumer review with replay/corruption/expiry examples |
| Reader binding mistaken for lifecycle contract | unsafe reference behavior | full reference contract + M02/L2 tests |
| Error catalog cannot represent M03 | ad-hoc/incompatible errors | version catalog with examples/client tests |
| Informational/config-only mapping drifts | wrong gates/versioning | classification fixtures |
| Secret/native response leaks | privacy failure | sanitize before persistence; scan every sink |
| Metadata operation expands to payload | Layer 1 boundary violation | least privilege and prohibited-operation audits |
| CP02/CP03 maturity overstated | false readiness | preserve status until evidence gates pass |
| Large manifest breaks bounds | failed discovery/publication | immutable artefact abstraction + oversize tests |
| Living spec drifts from M01/M02 | ownership/compatibility debt | clarify/converge/analyze before plan |

## 31. Operational Composition and Durable Management Delta

- Requests persist idempotent QUEUED state before enqueue and return 202 plus Location; provider
  calls are worker-only.
- Run state, cancellation, leases, retry/deadline, cursor/resume, candidates, manifests, health,
  references and receipts are durable across restart.
- Every route delegates to an application/query boundary or returns an explicit safe error; fixed
  UUID/status/empty-success responses are prohibited.
- Production supplies concrete wake, publish and metric adapters. The synchronous workflow is
  transition/reference code and is not mounted in production composition.
- L5-M01 consumes public M03 contracts and never imports M03 persistence.
- This delta cannot make CP03-v2 PASS without both thesis-core golden paths, UI entry, Layer 2
  handoff and restart recovery.
# Wave A durable-run delta (2026-10-16)

Validation and discovery are explicit commands only; a page read or refresh MUST create no run.
Accepted commands return `202`, a durable run location, progress/current step/timestamps/correlation
identity and server-authoritative cancel/retry/resume actions. Mongo results distinguish declared or
bounded observation from absolute schema. File results include container/path/identity/MIME/
extension/size/time/checksum/version plus eligibility reason and evidence. Unknown bounded evidence
defaults to `NEEDS_REVIEW`; clearly structured or unsupported files are `OUT_OF_SCOPE`.

The local browser profile demonstrates restart-safe JSON polling projections, but production M03
SQL/worker composition is not yet wired to the Wave A adapters. No CP03-v2 PASS is claimed.

## Durable candidate and provenance delta (2026-10-23)

- A candidate binds immutably to source, configuration, discovery run and exact connector adapter;
  it carries technical metadata, fact origin, per-item and candidate provenance, eligibility state
  and reason, canonical ordered structure, checksum, creation time and policy version.
- Candidate creation is permitted only after a valid completed discovery. Cancelled, expired,
  partial or otherwise invalid runs produce no candidate.
- Comparison against the latest durable candidate/manifest classifies `INITIAL`, `NO_CHANGE`,
  `CONFIG_ONLY`, `NON_BREAKING` or `BREAKING` before the new candidate is persisted.
- Candidate, asset projection and provenance are durable across restart. Empty/placeholder
  configuration or content is rejected; payloads above the current 10 MiB durable boundary fail
  explicitly with `L1-CANDIDATE-STORAGE-LIMIT` rather than silently losing data.
- Candidate and asset projections reject provider content and credential-shaped fields. Layer 1
  stores metadata and evidence only.

This delta does not publish a manifest, does not complete CP03-v2 and does not replace the pending
live-provider/restart acceptance checkpoint.

## Production review, publication and Layer 2 handoff delta (2026-10-23)

- Review and candidate decisions are organization-scoped, role-gated and optimistic-concurrency
  controlled. Every append-only decision records actor, reason, decision version, correlation ID
  and timestamp; historical evidence survives reject/request-changes.
- Publication requires an approved candidate, successful terminal discovery, current source/config
  binding, zero unresolved reviews and an idempotency key. One SQL transaction invokes the M01
  publication participant and writes manifest, reference, audit, outbox and receipt.
- Manifest history contains exact source/config/run/candidate/policy/adapter bindings, accepted
  assets, provenance and checksum. Source publication state is repository-derived.
- Layer 2 handoff exposes only published eligible assets and an expiring, revocable,
  organization-bound read reference. It contains an opaque credential reference, never material.
- Candidate structures above the inline limit use the PostgreSQL immutable artefact store with
  checksum deduplication and retention state.

No extraction, OCR or parsing is added to Layer 1.
