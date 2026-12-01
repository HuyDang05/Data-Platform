<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Thêm bước duyệt tài sản theo từng mục và provenance tài sản phục vụ Layer 3.
> - Bằng chứng nghiệm thu chính thức với nhà cung cấp thật chưa được thực hiện.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research — L1-M03 Connection Validation & Source Discovery

**Date**: 2026-10-12

**Status**: Complete; no unresolved clarification remains.

## R01 — Module shape

**Decision**: Create `data_platform.layer1_integration.m03_validation_discovery` as the single owning module. Keep only wiring in the Layer 1 composition root and coordinated M01-owned changes inside `source_registry`.

**Rationale**: This matches the constitution and prevents historical feature slices or generic Layer 1 folders from becoming ownership boundaries.

**Alternatives considered**: split validation, discovery, manifest, and reference into separate modules (fragments one lifecycle); put logic in generic `layer1/application` (ambiguous owner); introduce a service boundary (not the modular-monolith baseline).

## R02 — Durable execution and worker claims

**Decision**: PostgreSQL run rows are authoritative. A worker claims with a conditional transition and lease; Celery/Redis only wakes workers and may redeliver.

**Rationale**: Durable state, cancellation races, recovery, and exactly-once effects cannot depend on broker delivery semantics. A lease supports crash recovery without returning a terminal run to `RUNNING`.

**Alternatives considered**: broker acknowledgement as ownership (lost/duplicate ambiguity); Redis lock (split authority); long database transaction around provider I/O (lock exhaustion).

## R03 — Publication transaction

**Decision**: Use one PostgreSQL transaction coordinated by the M03 publish use case through public M01 and M03 participant contracts. The concrete composition adapter supplies one session/transaction; each participant writes only its own tables; the outer coordinator commits once.

**Rationale**: The spec requires one all-or-nothing user outcome. A local transaction is available in the modular monolith and satisfies atomicity without cross-repository imports or cross-owned writes.

**Alternatives considered**: saga/outbox compensation (eventually consistent half-state violates the observable requirement); M03 writing M01 tables (ownership violation); M01 writing M03 tables (same); two independent commits plus repair (not atomic); database stored procedure spanning owners (hides domain ownership).

## R04 — M01 publication compatibility

**Decision**: Introduce `M03PublicationFactV1` and an M01-owned publication participant. Deprecate the internal narrow `PublishFactReader` only after M01 consumer tests pass; do not silently expand its meaning.

**Rationale**: Candidate identity/status, organization, snapshots, fingerprint, classification, policy, and acknowledgement are mandatory gates. The producer owns the fact; the consumer owns how M01 applies its transition.

**Alternatives considered**: mutate the current dataclass in place without a contract (unreviewed semantic break); query M03 tables from M01 (cross-module persistence coupling); duplicate publish gates in M01 (drift).

## R05 — C05 convergence

**Decision**: Converge the still-DRAFT `TechnicalDiscoveryV1` into M03’s `TechnicalDiscoveryPageV1` before implementation. Add page identity/fingerprint, item/page limits, coverage delta, stable ordering, and cursor binding while preserving provider-neutral technical items.

**Rationale**: These fields are required to prove duplicate-page replay, partial coverage, bounded memory, corruption detection, and resume. Because C05 is still DRAFT, convergence before baseline is preferable to carrying an insufficient v1.

**Alternatives considered**: persist implicit page order in M03 (not reproducible); accept provider-native cursors/items (coupling/leak risk); immediately call it v2 (unnecessary before v1 baseline).

## R06 — Canonical representation and fingerprint

**Decision**: Implement named `sha256-canonical-json-v1`: allowlisted values, Unicode NFC, UTC timestamps, LF text, deterministic UTF-8 key order, canonical JSON numbers, explicit meaningful nulls, and stable identity sorting. Hash the bytes, not an ORM/Pydantic dump.

**Rationale**: The result must be independent of page/key order, locale, timezone, execution time, and serializer defaults and must remain reproducible from retained provenance.

**Alternatives considered**: ordinary `json.dumps(sort_keys=True)` (insufficient number/Unicode rules); database JSONB text (storage formatting is not a protocol); provider checksums as the manifest fingerprint (not cross-provider or config-aware).

## R07 — Candidate and large-manifest storage

**Decision**: Persist candidate/manifest metadata and canonical checksum in PostgreSQL. Inline canonical JSON up to 10 MiB; above that, write once to an immutable artefact port and persist a non-secret URI plus size/checksum. Publication verifies the artefact checksum again.

**Rationale**: This enforces the size rule without changing public manifest semantics and keeps large structures out of API responses and hot rows.

**Alternatives considered**: reject every manifest over 10 MiB (spec permits an artefact path); store arbitrary size in JSONB (memory/backup pressure); mutable object URI (reproducibility risk).

## R08 — Page persistence and memory bound

**Decision**: Validate and persist each accepted page fingerprint/checkpoint transactionally, then stream accepted normalized items into candidate assembly. Do not retain all provider pages in worker memory.

**Rationale**: A page cap alone does not prevent all-pages memory accumulation. Durable page identities allow exact replay/corruption decisions after a crash.

**Alternatives considered**: in-memory aggregation (resource violation); cursor-only checkpoint (cannot detect same page/different content); item-only dedupe without page identity (cannot explain replay).

## R09 — Contract versioning for revoke outcomes and errors

**Decision**: Add `ReferenceRevokeOutcomeV2` and `ProblemDetailsV2`. Keep existing v1 readers during migration and do not add new required semantics to v1.

**Rationale**: The new required organization/config/count/aggregate facts and a Layer 1-wide error catalog change meaning and requiredness, which the compatibility policy classifies as breaking.

**Alternatives considered**: mutate v1 (breaks consumers); optional fields forever (cannot establish truthful completeness); define M03-only ad hoc errors (fragments Layer 1 API).

## R10 — Reference material boundary

**Decision**: M03 stores and returns only `credential_ref_id` and optional TLS profile reference. Layer 2 resolves secret material directly with workload identity after M03 verifies `layer2-ingestion` audience and reference bindings.

**Rationale**: It prevents M03 from becoming a secret proxy and makes zero-secret persistence and output structurally testable.

**Alternatives considered**: short-lived token issued by M03 (still secret material); encrypted secret in reference (wrong owner and leak surface); provider session handle (native coupling).

## R11 — Retention and cleanup

**Decision**: Retain immutable manifests, config references, publication audit/events, and sanitized run summaries for the thesis-system lifetime. Detailed step evidence expires after 90 days through an audited cleanup command that preserves hashes, summaries, and referential integrity.

**Rationale**: This balances reproducibility with bounded sensitive operational detail and implements the explicit retention requirement.

**Alternatives considered**: delete whole runs (breaks provenance); retain all evidence indefinitely (unbounded exposure); database TTL without audit (not explainable).

## R12 — Verification topology

**Decision**: Use real PostgreSQL for migrations, transactions, claims, rollback, restore, and the CP03 golden path. Use deterministic M02 ports for six-source classification/fault/property suites, and require real M02 PostgreSQL operational conformance before CP03 can pass.

**Rationale**: M03 must prove its orchestration independently while respecting M02 transport ownership. CP03 specifically names PostgreSQL and cannot be passed by in-memory fakes alone.

**Alternatives considered**: all-fake CP03 (false integration claim); M03 implementing provider clients (ownership violation); wait for all six real providers before implementing any M03 domain logic (unnecessary coupling).

## R13 — Global activation

**Decision**: Build module-local composition first. Change `LAYER1_IMPLEMENTED` and foundation bootstrap only after contract, migration, security, performance, and CP03 evidence approval.

**Rationale**: The repository baseline explicitly keeps Layer 1 disconnected. Planning and implementation do not imply production readiness.

**Alternatives considered**: activate when routes compile (insufficient evidence); leave permanent dead code (no delivery path); bypass composition with test-only imports (does not prove architecture).
