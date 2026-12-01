<!-- as-built-note -->
> **Ghi chú as-built (2026-12-01).** Nội dung bên dưới là nghiên cứu và phương án được cân nhắc **ở giai đoạn thiết kế**, giữ lại để trình bày lý do lựa chọn. Những điểm hiện thực khác với thiết kế ban đầu:
>
> - Ghi chú cũ nói chưa có runtime L3-M04; nay đã composition và phục vụ tìm kiếm thật.
> - RRF do Layer 4 thực hiện, không ở M02.
>
> Hành vi hiện tại xem [spec.md](spec.md) và [plan.md](plan.md).

<!-- as-built-note -->-end
# Research: L3-M02 — Vector Index

**Date**: 2026-11-20
**Status**: Phase 0 complete; external facts are explicit capability gates

## 1. M07 materialization contract

**Decision**: Keep `ChunkEmbeddingReaderV1` stable and add M07-owned
`ChunkEmbeddingMaterializationReaderV2`. It resolves exact chunk/embedding sets, pages rows, opens
bounded post-mask text/dense payloads, and exposes lexical profile/vocabulary/corpus constants with
ordered checksums sufficient to reproduce published roots.

**Rationale**: V1 is an uncomposed/unverified facade. Its vector open returns an opaque handle, chunk
text is a protected handle and no public lexical reader exists. V2 maps to M08 entries and prevents
private M07 access.

**Alternatives considered**: modifying V1, private `ArtifactPort`/SQL access, M07 `SearchChunks`, or
recomputing BM25 are rejected for compatibility, boundary or fidelity reasons.

## 2. M08 route and version

**Decision**: Treat runtime-wired read-by-ID `PublishedManifestReaderV2` as existing, but route M02
only through M04. Historical lookup/discovery requires an additive list/event contract before
reconciliation; M02 never chooses `latest`.

**Rationale**: Tests fail closed on returned tenant/version/checksum/lifecycle, but the current UoW
lookup discards requested version before loading and no list-head/list-since contract exists.

## 3. Dense storage and metric

**Decision**: Use `vector(1024)`, retain owner float32 checksums, use cosine semantics, keep exact scan
as oracle and HNSW as derived acceleration.

**Rationale**: Official pgvector supports vector HNSW up to 2,000 dimensions and cosine. Approximate
indexes trade recall for speed. `halfvec` would introduce precision loss against the M07 baseline.

**Alternatives considered**: IVFFlat, halfvec and inner product are rejected by fit, fidelity or the
approved metric.

Sources: [pgvector README](https://github.com/pgvector/pgvector),
[Supabase HNSW guide](https://supabase.com/docs/guides/ai/vector-indexes/hnsw-indexes).

## 4. Capability matrix

**Decision**: CP00 records PostgreSQL/extension versions and probes types, indexes and settings.

| Capability | Selection |
| --- | --- |
| pgvector `<0.7.0` | No `sparsevec`; term-weight lexical; exact/bounded dense |
| pgvector `>=0.7.0` | `sparsevec` eligible when every row/query nnz ≤1,000 |
| pgvector `>=0.8.0` | Filtered HNSW may use `hnsw.iterative_scan = strict_order` |
| Unknown/failed probe | Block or use exact/term fallback; never assume |

Probe `vector(1024)`, cosine HNSW, `sparsevec`, representative nnz, iterative settings and sanitized
`EXPLAIN (ANALYZE, BUFFERS)`. Source: [pgvector changelog](https://github.com/pgvector/pgvector/blob/master/CHANGELOG.md).

## 5. Lexical strategy

**Decision**: Preserve M07 zero-based term IDs/weights as canonical term rows. When gates pass, derive
`sparsevec` using `term_id + 1`; score exact inner product and keep original checksums. Do not use sparse
cosine/HNSW for the baseline.

**Rationale**: M07 score is dot product. The 1,000 limit is per-vector nonzero elements, not total
vocabulary; approximately 3,693 vocabulary terms are valid if each row respects nnz.

**Alternatives considered**: full-text search, new tokenization/IDF and sparse cosine change M07 semantics.

## 6. Filtered HNSW

**Decision**: Tenant/current/profile/business filters are SQL predicates. On pgvector ≥0.8, the first
candidate is strict iterative HNSW with recorded bounds; incomplete eligible top-k or failed parity
falls back to exact.

**Rationale**: Official docs warn approximate filtering can return fewer than `LIMIT`; iterative scans
continue scanning and strict mode preserves distance order.

**Alternatives considered**: relaxed order is benchmark-only; manual overfetch is inferior to exact at
391 rows; partitioning waits for measured tenant cardinality.

## 7. HNSW gate

**Decision**: Exact and HNSW run all locked dense queries. Activate HNSW only with Recall@10 ≥0.99,
no R@1/R@5 regression, complete filtered top-k and reported tolerance/rank diff. Otherwise use exact.
Record cold/warm p95, `m`, `ef_construction`, `ef_search`, iterative mode and bounds.

**Alternatives considered**: inherent parity, hidden tuning diffs, or changed ground truth are rejected.

## 8. Visibility and recovery

**Decision**: Reuse M01's pattern—immutable local membership plus M04-authorized visibility—but with
M02 contracts/tables. Local page receipt commits with rows; M04 checkpoint/receipt/head is separate.

**Rationale**: There is no cross-schema transaction/2PC; exact replay closes the crash window. M02's
verified state alone is never current.

## 9. Roots and checksums

**Decision**: Store owner checksums unchanged and add `L3-M02-VECTOR-ROOT-1` binding organization,
manifest/artifact/profile/collection roots, page and ordered item tuples. First prove M07 published root
ordering; never substitute the M02 root for an owner root.

**Alternatives considered**: treating collection, shard, row and vector checksums as interchangeable is rejected.

## 10. Package and integration

**Decision**: Mirror M01 module layers under `layer3/vector_index`; extend top-level composition
additively behind a separate capability only after CP02.

**Rationale**: Current Layer 3 router/worker is M01-specific and M04 is blocked. Premature generic reuse
would create ambiguity and falsely claim M04 maturity.

**Alternatives considered**: feature-number package, M01-owned vector tables and a premature generic
router are rejected.

## Research resolution

All unknowns have a decision. Real version/runtime facts remain CP00/CP04 probes with fallbacks, so no
`NEEDS CLARIFICATION` remains.
