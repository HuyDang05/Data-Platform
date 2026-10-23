# Data Model — L1-M03 Connection Validation & Source Discovery

**Status**: Design candidate; no migration or runtime implementation is claimed.

**Ownership**: L1-M03 owns every entity below unless another owner is explicitly named.

## Aggregate model

### ValidationRun

Durable aggregate keyed by `validation_run_id` with organization/source/config identity, immutable config hash, adapter key/version/checksum, validation-policy version, budgets/deadline, request/correlation/causation context, state, attempt/lease data, timestamps, terminal error, and observed-health revision.

Rules:

- exactly one non-terminal validation run may exist per config;
- `QUEUED → RUNNING|CANCELLED|EXPIRED`; `RUNNING → SUCCEEDED|FAILED|CANCELLED|EXPIRED`;
- claim is compare-and-set with owner/lease expiry; lease recovery starts a new attempt but never changes a terminal result;
- snapshots and policy/budget fields never change after queueing;
- request equality is decided by the command receipt’s canonical request hash.

### ValidationStepResult

One ordered result per run/attempt/step with step name/order, status, timing, safe retry summary, evidence JSON, evidence size/truncation, normalized error code, and native-error fingerprint.

The seven step names and order are closed. Evidence is sanitized before write and capped at 32 KiB. After the first failure, later steps are `SKIPPED`; cleanup is not represented as a step.

### ObservedHealth

Latest and historical time-stamped observation keyed by source and monotonically increasing upstream revision. It binds to organization/source/config/validation run, health state, safe reason/warnings, and observed time. It never changes M01 lifecycle.

### DiscoveryRun

Durable aggregate keyed by `discovery_run_id` with exact successful validation, config hash, adapter snapshot, discovery-policy version, original budgets/deadline, state, attempt number, lease, progress, coverage summary, last safe checkpoint, terminal reason, candidate ID, and request context.

Rules:

- exactly one non-terminal discovery run may exist per config;
- queue requires exact validation success no older than 900 seconds;
- `QUEUED → RUNNING|CANCELLED|EXPIRED`; `RUNNING → SUCCEEDED|PARTIAL|FAILED|CANCELLED|EXPIRED`;
- an eligible `PARTIAL` keeps the same run ID, increments attempt, and resumes only with unchanged config/adapter/policy/budget snapshot;
- terminal states never return to `RUNNING`; `PARTIAL` is resumable through an explicit attempt transition, not a state rewrite;
- only `SUCCEEDED` may own a publishable candidate.

### DiscoveryPageReceipt

Immutable accepted-page record keyed by `(discovery_run_id, page_id)` with attempt, sequence, page fingerprint, item count/bytes, coverage delta, cursor checksum/reference, accepted time, and canonical item-batch pointer.

An identical page replay is a no-op. The same page ID with another fingerprint is corruption and fails the attempt. Page size is 1–1,000 items and API/contract bytes remain within configured bounds.

### DiscoveryCheckpoint

Current resume projection per run with last accepted page/sequence, opaque bound cursor ciphertext-free value, cursor checksum, completed/unresolved scope, accepted page/item counts, warning codes, and update time. It stores no provider token classified as a credential or sensitive locator.

### ManifestCandidate

Immutable candidate keyed by `candidate_id`, binding organization/source/config/config hash, discovery run/attempt, validation run, adapter snapshot, policy/algorithm versions, sanitized scope/capabilities/protocol revision, canonical structure location, byte size/checksum/fingerprint, change type, safe diff, provenance, created time, and status.

Candidate states are `READY`, `PUBLISHED`, `REJECTED`, and `EXPIRED`. Only `READY` under 900 seconds may publish. `NO_CHANGE` is retained as a result/provenance candidate but never creates a manifest/reference.

### SourceManifest

Immutable published aggregate keyed by `manifest_id` with a source-scoped monotonic `manifest_version`, all `SourceManifestV1` provenance/bindings, canonical inline content or immutable artefact pointer, fingerprint, change type, `CURRENT|SUPERSEDED`, publication time, and nullable supersession metadata.

One partial unique constraint permits at most one `CURRENT` manifest per source. Published content and version never change; supersession updates only lifecycle metadata. `(source_id, manifest_version)` is unique.

### ConnectorReadReference

Immutable binding keyed by UUIDv7 `reference_id` with organization/source/config/manifest/adapter identity, sanitized public connection config/scope, `credential_ref_id`, optional `tls_profile_ref_id`, allowed Layer 2 capabilities, issued/expiry time, `ACTIVE|REVOKED|EXPIRED`, aggregate version, and revoke metadata.

Only `ACTIVE → REVOKED|EXPIRED` is allowed. A partial unique constraint permits one active reference per source. Renewal/replacement creates a new ID; a revoked/expired row never becomes active.

### PublicationReceipt

Idempotent result keyed by `(organization_id, command_kind, idempotency_key)` with canonical request hash, candidate/source/config IDs, response body/status, correlation, creation/expiry time, and committed transaction marker. Equal replay returns this result; changed request conflicts.

### InboxReceipt

Deduplication record keyed by producer/event or intent ID with type, aggregate/version, payload hash, status, outcome ID, first/last seen time, and safe failure. It provides exactly-once effects over at-least-once delivery.

### AuditEvent and OutboxEvent

Append-only safe audit and transactional event records. Outbox uniqueness is `(aggregate_id, aggregate_version, event_type)` and dispatch state/lease does not alter business payload. Audit contains actor/action/result, before/after hash, request/correlation, and sanitized metadata.

## PostgreSQL ownership map

All tables use schema `layer1_integration`; M03 owns only the `m03_` prefix.

| Table | Purpose | Principal constraints/indexes |
| --- | --- | --- |
| `m03_validation_runs` | validation aggregate/lease | one non-terminal per config; state/time/lease indexes |
| `m03_validation_step_results` | ordered bounded evidence | unique run/attempt/step; evidence-size check |
| `m03_observed_health` | health history/current read | unique source/upstream revision; latest index |
| `m03_discovery_runs` | discovery aggregate/lease/coverage | one non-terminal per config; validation/config/adapter FKs-by-value |
| `m03_discovery_page_receipts` | page replay/corruption proof | unique run/page ID and run/sequence |
| `m03_discovery_checkpoints` | current resume state | one row per run; counts and checksum checks |
| `m03_manifest_candidates` | immutable candidate/provenance | source/config/run indexes; status/age gate |
| `m03_source_manifests` | immutable published history | unique source/version; one current per source |
| `m03_read_references` | Layer 2 handoff lifecycle | one active per source; expiry/state indexes |
| `m03_command_receipts` | 24-hour idempotency | unique org/kind/key; expiry index |
| `m03_inbox_receipts` | intent/event dedupe | unique producer/message ID; aggregate ordering |
| `m03_audit_events` | append-only audit | org/source/action/time indexes |
| `m03_outbox_events` | durable event delivery | unique aggregate/version/type; dispatch lease index |

M03 references M01-owned identifiers as immutable UUID/string facts but declares no database foreign key to M01 tables and performs no cross-module join. Consistency is established through public snapshot/participant contracts.

## Relationships

- One validation run contains exactly seven ordered step results per completed attempt and produces zero or one health observation.
- One discovery run references one exact validation run and contains many page receipts, one checkpoint projection, and at most one candidate.
- One candidate compares with zero or one current manifest and, except `NO_CHANGE`, may produce exactly one new manifest through publication.
- One current manifest has at most one active reference; replacement supersedes/revokes the previous pair atomically.
- A publication receipt binds the M01 config transition and M03 manifest/reference/audit/outbox effects committed in the same transaction.
- A revoke inbox receipt produces one `ReferenceRevokeOutcomeV2` and zero or more reference terminal transitions.

## Canonical structure values

Each structural item has `kind`, stable `identity`, nullable `parent_identity`, deterministic `ordinal` where meaningful, and an allowlisted attributes object. Source-specific required identity/attributes follow BR08:

- PostgreSQL: schema/relation, relation kind, ordered columns, native type/nullability/default, constraints, indexes, comment hash.
- MongoDB: collection/view, options, declared validator, indexes; never sampled documents.
- S3-compatible and Drive: scoped object/file identity, size, version/ETag/checksum, MIME, and modified time only as fallback content version.
- REST/OpenAPI: normalized server/path/method/operation/schema/security; never invoke business operations.
- MCP: revision/capabilities and resource/template/tool/prompt identity/schema; never `resources/read` or `tools/call`.

Duplicate `(kind, identity)` invalidates the candidate. The fingerprint input excludes run/manifest IDs, generation time, latency, health, warning order, execution fields, and mutable lifecycle metadata.

## State transitions

### Validation

```text
QUEUED ──claim──> RUNNING ──all seven pass──> SUCCEEDED
   │                  ├──terminal failure───> FAILED
   ├──cancel──────────> CANCELLED            ├──cancel──> CANCELLED
   └──snapshot/lease──> EXPIRED              └──invalid snapshot/deadline──> EXPIRED
```

First valid terminal compare-and-set wins a cancel/complete race. The loser reads the canonical terminal state and emits no effect.

### Discovery

```text
QUEUED ──claim──> RUNNING ──complete──> SUCCEEDED + candidate
   │                  ├──bounded incomplete──> PARTIAL ──explicit eligible resume──> new attempt
   ├──cancel──────────> CANCELLED
   └──snapshot stale──> EXPIRED
                      ├──non-resumable error──> FAILED
                      ├──cancel───────────────> CANCELLED
                      └──snapshot/deadline────> EXPIRED
```

### Manifest and reference

```text
manifest:  CURRENT ──replacement publish──> SUPERSEDED
reference: ACTIVE  ──replacement/revoke───> REVOKED
           ACTIVE  ──clock transition─────> EXPIRED
```

No reverse transition exists. Renew is `old ACTIVE → REVOKED` plus `new ACTIVE` under one M03 transaction.

## Atomic publication write set

Under one outer PostgreSQL transaction:

1. M01 participant locks source/config, verifies the exact `M03PublicationFactV1`, and prepares config lifecycle/audit/outbox writes.
2. M03 participant locks the source’s current manifest/reference and candidate, allocates the next version, supersedes/revokes old rows, inserts new manifest/reference, audit/outbox, and receipt.
3. The coordinator commits once after both report success. Any exception rolls back all writes.

The transaction context is opaque at public application boundaries. Neither participant receives another module’s repository or ORM type.

## Retention and deletion

- Immutable manifests, config-reference bindings, publication audit/events: retained for system lifetime.
- Command receipts: at least 24 hours; deletion only after no active recovery window.
- Detailed validation-step/page evidence: 90 days.
- Sanitized run/candidate summaries, hashes, policy/algorithm versions, and evidence linkage: retained long-term.
- Cleanup selects only expired detail rows, verifies no required provenance dependency, deletes in bounded batches, and appends an audit record.

## Migration rules

- `l1m03_0001` follows `l1m01_0001`, creates only `m03_*`, constraints, and indexes, and is repeatably verified from an empty database and from the M01 head.
- Downgrade drops only M03 objects. It does not drop `layer1_integration`, M01 tables, or shared extension state.
- Operational rollback after publication uses forward correction and route/worker disablement; destructive downgrade is not a production rollback strategy.

## Candidate asset snapshot delta (2026-10-23)

`ManifestCandidate` additionally records `policy_version` and sanitized `provenance`. Its immutable
binding contains source ID, configuration version ID and discovery run ID; provenance contains the
connector key, exact adapter version/checksum, configuration hash, fact origin and bounded metrics.
Each canonical asset item contains stable identity/hierarchy, technical metadata, eligibility state
and reason, fact origin and item provenance. Canonical ordering precedes checksum calculation.

The latest durable candidate is the comparison base for `INITIAL`, `NO_CHANGE`, `CONFIG_ONLY`,
`NON_BREAKING` and `BREAKING`. Candidate rows and their artefact payload survive restart. Invalid
terminal runs write no candidate, and oversized payloads fail explicitly at the storage boundary.
