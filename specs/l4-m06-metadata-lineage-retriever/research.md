<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Được nối thật bởi `layer4/wiring/` khi `DATA_PLATFORM_ENABLE_LAYER4_UNIFIED_ACCESS_RUNTIME` bật; composition riêng của module mặc định tắt.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L4-M06 Metadata & Lineage Retriever

**Baseline**: `97f1409830dd8419acde56b6631a02ec7e8a22a2`
**Purpose**: resolve Phase 0 choices without converting producer gaps into assumed APIs.

## R-01 - Owning module and compatibility shim

**Decision**: create one stateless `data_platform.layer4_access.m06_metadata_lineage_retriever` package. Keep
the thin `data_platform.layer4_access.metadata_lineage` file only as a reviewed compatibility shim until
M01 consumers migrate and parity tests permit removal.

**Rationale**: M06 needs domain, application, public-contract and adapter boundaries; expanding the
thin two-reader wrapper would hide ownership and incomplete producer semantics.

**Alternatives considered**: grow the thin file, put head logic in M01, or create a ninth resolver.

## R-02 - Separate call positions, one owner

**Decision**: expose `ResolveCurrentSnapshot`, `VerifyPinnedSnapshot`, `ReadAuthorizedCatalog`,
`TraceTypedLineage` and `RevalidateSnapshot`. Snapshot authority uses a separate public request/result
pair from M02-planned catalog/lineage execution.

**Rationale**: pre-plan binding has no plan/step, while catalog/trace carries M02 necessity/budget.

**Alternatives considered**: one nullable request, M01-private resolution, or M06 orchestration.

## R-03 - Strict M06-owned public V1 contracts

**Decision**: publish four Draft 2020-12 schemas: snapshot-authority request/result and
metadata-lineage execution/result. DTOs map to framework-free values; only adapters import L3-M04.

**Rationale**: producer DTOs are incomplete; M06 needs stable, claim-specific consumer semantics.

**Alternatives considered**: re-export L3 DTOs, schema-free protocols or OpenAPI-only design.

## R-04 - Exact snapshot authority

**Decision**: a verified binding requires organization/scope/manifest ID-version-checksum, receipt
ID/checksum with COMPLETED attestation, eligibility, head token and required projection versions.
Missing proof is NOT_READY. PINNED requires history permission/reason and no CURRENT fallback.

**Rationale**: Head V1 lacks receipt-state attestation/projection values and PINNED verification.

**Alternatives considered**: infer completion, use latest, substitute selectors or query tables.

## R-05 - Server-owned policy and capability proof

**Decision**: every request carries principal, org, purpose, policy ID/version/checksum, scopes,
effective filters, obligations and per-dimension producer proofs. Any unsupported mandatory
dimension yields zero calls and FILTER_UNSUPPORTED/NOT_READY.

**Rationale**: post-read filtering leaks existence and distorts pagination.

**Alternatives considered**: broad fetch then trim, omit obligations or trust client roles.

## R-06 - Typed reference directive

**Decision**: require exact ARTIFACT, RECORD, FACT, CHUNK, DOCUMENT_ELEMENT, GRAPH_NODE,
GRAPH_RELATION, CITATION, CATALOG_OBJECT or SOURCE_REFERENCE with ID/version/checksum and known
pointers. M02 publishes a lineage-specific directive; M06 never reconstructs it from text.

**Rationale**: L3 anchors omit key types and exact checksum prevents cross-version stitching.

**Alternatives considered**: names, filenames, topology, arbitrary metadata or internal lookup.

## R-07 - Claim-specific completeness

**Decision**: a versioned ruleset maps verified links to COMPLETE, PARTIAL or MISSING. PARTIAL only
permits named optional absence; dependency/timeouts remain operational. Node evidence never proves
a relation.

**Rationale**: L3 generic completeness is not assertion-level proof.

**Alternatives considered**: link count, confidence, or any nonempty-chain promotion.

## R-08 - Locator availability

**Decision**: preserve PRESENT, NOT_PROVIDED and NOT_APPLICABLE for PDF/Drive/Mongo/run/L1 fields.
A page/span can be sufficient without line under the ruleset; no display-derived field.

**Rationale**: valid producer contracts differ and absence must be deterministic.

**Alternatives considered**: universal locator, empty strings or inferred provider metadata.

## R-09 - Catalog, cursor and cache profile

**Decision**: CATALOG stays disabled until a producer-filtered public read exists. Continuation stays
disabled until the cursor binds tenant/principal/purpose/policy/selector/anchor/filter/traversal.
Cache is absent.

**Rationale**: catalog is internal-only and current cursor binding is insufficient.

**Alternatives considered**: SQL, broad fetch, wrapping cursor or server sessions.

## R-10 - Port isolation and status normalization

**Decision**: use CurrentHeadAuthority, PinnedSnapshotAuthority, ReceiptEligibility, CatalogRead,
LineageRead, TypedReferenceResolver and SnapshotRevalidation ports. Adapters normalize statuses and
never map denial/unavailable to NOT_FOUND.

**Rationale**: producer changes stay at adapters and zero-call blockers remain testable.

**Alternatives considered**: L3 DTOs throughout or infrastructure exceptions as control flow.

## R-11 - Bounds, retry and determinism

**Decision**: page/lineage limit <=100, max edges <=12, one page/call per operation, timeout <=5000
ms and transient retry 0..2 inside the original deadline. Retry never changes request authority.
Cycles terminate; different versions never dedupe.

**Rationale**: aligns with M02 budgets without hidden fan-out.

**Alternatives considered**: recursive fan-out, hidden pagination, implicit retry or late results.

## R-12 - Evidence, rollout and rollback

**Decision**: capabilities default disabled. CURRENT unlocks after receipt attestation; PINNED after
history transport; TRACE after selector/node/reference proof; CATALOG after filter pushdown; release
after revalidation and POST. Rollback disables adapters/capabilities and preserves L3 truth.

**Rationale**: schema/fake evidence cannot satisfy CP02/CP05/CP06.

**Alternatives considered**: import-based readiness, cross-SHA evidence or mock promotion.

## Resolved unknowns and producer blockers

No implementation-choice clarification remains. Cross-owner blockers live in
`contracts/producer-dependencies.md`; they are capability gates, not permission to patch L3-M04.
