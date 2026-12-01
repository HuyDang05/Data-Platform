<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Thêm migration `l3m01_0002`–`0004` cho index và lookup key phục vụ Layer 4.
> - Thêm timeout đọc và phân trang keyset.
> - Không có thành phần lưu dữ liệu gốc (code raw cũ đã gỡ).
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Phase 0 Research: L3-M01 — Curated Data Store

**Date**: 2026-11-20
**Repository baseline**: `4ffec4c404de9233f8d88182b7d67c831ba16174` plus inspected uncommitted
M08 manifest-reader candidate files
**Result**: all planning unknowns are resolved

## R-01 — Module boundary and package

**Decision**: create exactly one owner package, `data_platform.layer3_storage.m01_curated_store`, with
domain/application/ports/infrastructure/public separation. Shared `layer3/materialization.py` may
coordinate but owns no state and is not a fifth module.

**Rationale**: the constitution requires one owning module and dependency direction; ADR-L3-001 fixes
four Layer 3 modules. L3-M01 owns curated state only.

**Alternatives considered**: restoring the Raw Data & Object Store, combining all Layer 3 persistence,
or treating CP03 as a module. All are rejected because they violate the current ADR/ownership model.

## R-02 — Persistence and migration ownership

**Decision**: use PostgreSQL schema `layer3_curated` with an independent M01 migration chain,
version table and writer/reader roles. M01 never joins or writes `layer2_processing` or
`layer3_catalog` directly.

**Rationale**: ADR-L3-004 selects the shared PostgreSQL project with separate schemas/roles; the
constitution requires module-owned migrations. Existing Layer 2 conventions prove independent
schema/version-table setup and forward corrective migrations.

**Alternatives considered**: reuse Layer 2 migrations, let M04 write M01 tables, or create another
database. They are rejected for ownership or ADR conflicts.

## R-03 — Stable identity, immutable version and membership

**Decision**: model stable business identity separately from immutable versions and from manifest
membership. Artifact identity/version/checksum is an immutable anchor. Membership links a versioned
object to a manifest; a local current-scope projection selects visible memberships.

**Rationale**: this prevents per-manifest entity duplication, supports history and permits one entity to
remain active when one of several current memberships is removed.

**Alternatives considered**: entity copies per manifest, in-place version updates and global tombstone
on any omission. Each breaks BR02, audit or shared-membership semantics.

## R-04 — Current-head authority without a cross-schema join

**Decision**: L3-M04 issues `CuratedVisibilityCommandV1` only after its receipt is `COMPLETED` and its
head CAS succeeds. M01 atomically updates its own `current_scope_projection` using an expected previous
version. Reads fail closed when the local projection does not match the M04-issued binding.

**Rationale**: M04 remains authority while M01 serves without catalog-schema access. A crash between
M04 CAS and M01 projection causes temporary not-ready behavior, not exposure of partial/wrong-head data.

**Alternatives considered**: cross-schema view, M01 choosing newest manifest, or a distributed
transaction. All are rejected by ownership and recoverability constraints.

## R-05 — Upstream reader compatibility

**Decision**: extend only public owner contracts to authorize Layer 3 consumers and lock exact
manifest-entry-to-reader bindings. Use M04 V2, M05 V2 and M06 V1 reader semantics. M08 V2 manifest
remains owned by M08 and consumed by M04; M01 receives an exact routed binding from composition.

**Rationale**: current source has exact paged readers but their consumer literals exclude Layer 3.
The M08 V2 reader/query/test are uncommitted candidates and not runtime-wired.

**Required additive deltas**:

- M04: Layer 3 consumer, exact artifact→batch/root mapping, document locator/source asset and classification.
- M05: Layer 3 consumer, exact artifact mapping, entity-type coverage and relation evidence.
- M06: Layer 3 consumer, exact artifact mapping, accepted-only value access, processor/review basis.
- M08/M04: runtime-wired exact manifest route; head/list-since remains M04 intake responsibility.

**Alternatives considered**: private imports, direct Layer 2 SQL or claiming candidate files are stable.
All are rejected by the constitution and evidence policy.

## R-06 — Source references and evidence ownership

**Decision**: L3-M04 owns the complete source-reference/evidence/lineage catalog. M01 stores immutable
verified pointer IDs/checksums only. Before page acceptance, composition obtains an M04 validation
receipt bound to organization, artifact, page root and reference set; M01 persists that receipt binding.

**Rationale**: traceability remains complete without duplicating provider metadata/source payload.

**Alternatives considered**: duplicate source rows in M01, store free-form strings or validate only in
Layer 4. These are rejected for ownership or fail-closed integrity reasons.

## R-07 — PII classification and safe reads

**Decision**: classification is an owner-supplied exact binding, never inferred by M01. Every returnable
field/value carries classification or a binding reference. Missing classification for a PII-capable or
unknown field is a non-retryable integrity/policy failure. Layer 4 owns request-time masking.

**Rationale**: M04 record fields do not uniformly carry classification while chunking input does carry
sensitivity/access policy. Neither “public” nor null is a safe semantic default.

**Alternatives considered**: infer from names, rely only on application discipline, or mask at write.
All are rejected as unsafe or ownership violations.

## R-08 — Field-state storage

**Decision**: keep only query-worthy typed core columns and store the complete field map with state,
typed normalized value, empty subtype, classification, evidence and field checksum. Non-`VALID` states
carry no invented value; typed projections must equal the authoritative field map.

**Rationale**: all seven states survive while Customer 360 queries stay bounded.

**Alternatives considered**: SQL NULL coercion, a column per source field, or opaque JSON only. Each
loses semantics, drift tolerance or bounded queryability.

## R-09 — Page idempotency and roots

**Decision**: identify a page by organization + manifest + group + artifact identity/version + page key
and checksum. One transaction inserts immutable objects/memberships and a local page receipt. Exact
replay returns the stored result; checksum/root mismatch is terminal. Root algorithms are versioned.

**Rationale**: this handles a worker crash after M01 commit and before the M04 checkpoint.

**Alternatives considered**: transport exactly-once, delete-before-retry or Redis-only dedupe. None is
a durable, safe correctness mechanism.

## R-10 — Read-port shape and authorization

**Decision**: expose typed entity/record/fact/document/member/relation operations. Every request carries
trusted auth plus exactly one current or pinned visibility selector. Cursors are opaque and bound to
tenant/query/visibility; responses include identity/version/provenance/classification.

**Rationale**: explicit operations support bounded indexes and prevent an unrestricted query surface.

**Alternatives considered**: direct Layer 4 SQL, generic filter language or an M01 business HTTP API.
All are rejected by module scope/security.

## R-11 — Legacy Layer 3 ports

**Decision**: keep legacy artifact/publication ports isolated for compatibility, but forbid them from
new L3-M01 composition through architecture tests.

**Rationale**: they model removed staging/raw semantics. Deletion is a separate deprecation decision.

**Alternatives considered**: adapt them to curated writes or delete them now. Both create semantic or
scope regressions.

## R-12 — Verification and evidence

**Decision**: deterministic contract/domain/replay/security tests come first; capability-gated real
PostgreSQL and Quang Huy runs add integration/performance evidence. CP03 records exact commit,
environment, manifests, checksums, counts/roots, permissions, query plans and measurements.

**Rationale**: constitution principle VI forbids checkpoint claims without evidence. Synthetic evidence
is labeled and never promotes live acceptance.

**Alternatives considered**: plan completion as PASS, skipped real integration as PASS, or aggregate
references as record counts. All are rejected.
