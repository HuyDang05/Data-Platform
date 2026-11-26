# L3-M02 Vector Index

> **Current state (2026-11-26).** Committed and composed by `layer3/runtime.py` when enabled; serves Layer 4 lexical and dense search in real
> development runs. Migration head `l3m02_0004`.
> The sections below are the module's design and as-built notes; dated statements about readiness
> describe the day they were written. Formal checkpoint status stays as recorded in
> `docs/integration/`. Whole-system view: `docs/architecture/system-overview.md`.

As-built 2026-11-20 (uncommitted working tree on base `6f13afd6`). Status: **local candidate;
L3-CP04 BLOCKED** (no real PostgreSQL/pgvector target, no L3-M04 runtime, no locked real corpus in
this workspace). See `docs/integration/layer3/checkpoints.md`.

M02 materializes exactly the L2-M07 `CHUNK_SETS` and `EMBEDDING_SETS` entries of an M08 published
manifest, routed by L3-M04, and serves Layer 4 independent lexical (A) and dense (B) top-k. It does
**not** chunk, mask, embed, tokenize, build a vocabulary, recompute IDF/BM25, rerank, fuse (RRF),
select a manifest head, issue receipts or expose a business HTTP route.

## Boundaries

| Concern | Owner | M02 behavior |
| --- | --- | --- |
| Chunk text, masking, dense model, lexical BM25 | L2-M07 | Read only through `chunking_embedding.public.v2` (`ChunkEmbeddingMaterializationReaderV2`) |
| Manifest registry, references, checkpoint, receipt, current head | L3-M04 | Consumed through ports (`ports/metadata_authority.py`); adapters in `infrastructure/adapters/m04_metadata.py` fail closed |
| Vector storage, membership, current projection, search | **L3-M02** | Schema `layer3_vector` only |
| Hybrid/RRF, query preparation, serving policy | Layer 4 | M02 returns separate A/B result sets; queries arrive already prepared (dense vector or term weights) |

## Layout

```text
public/v1/      VectorWritePortV1, VectorSearchPortV1, VectorVisibilityPortV1 (DRAFT)
domain/         identities, chunks/citations, dense, lexical, materialization, membership,
                search policy, canonicalization (L3-M02-VECTOR-ROOT-1), errors — framework-free
ports/          repositories, search executors + CapabilityState, M07 page source/owner roots,
                M04 authority, audit
application/    WriteVectorPage, ReconcileArtifact, ApplyVectorVisibility, SearchDense,
                SearchLexical, project_hits
infrastructure/ db (models, repositories, membership CAS, exact dense, HNSW, lexical, capability
                probe, runtime/roles), adapters (M07 V2, M04), audit
workers/        VectorArtifactMaterializer + Celery task `layer3.m02.vector-materialization.v1`
composition.py  compose_vector_index(...)
```

## Data and migrations

* Schema `layer3_vector`, version table `layer3_vector.alembic_version_l3_m02`,
  `migrations/alembic-layer3-vector.ini`, chain `migrations/layer3/vector/versions/l3m02_0001…0004`
  (core anchors + roles → content → `vector(1024)` + HNSW → optional `sparsevec`).
* `Layer3VectorMigrationRunner` is **opt-in**: it needs the pgvector extension, so it is not part of
  `OrderedMigrationRunner` and `l3m02_0004` is not in the supported-head set until CP00 passes.
* Roles: `l3_m02_migrator` (schema USAGE/CREATE), `l3_m02_writer` (INSERT-only on immutable content,
  UPDATE only on artifact state/memberships/current projection), `l3_m02_reader` (SELECT + audit
  INSERT). No DELETE, no Layer 4 base-table grant, no cross-schema grant.
* Owner content is immutable: same identity/version with another checksum is
  `L3-M02-INTEGRITY-CONFLICT` and never overwrites. Lexical term rows (`m02_lexical_term_weights`,
  original zero-based M07 term ids) are the authority; `sparse_projection` (`term_id + 1`, nnz ≤ 1000)
  is derived and only exists on pgvector ≥ 0.7.

## Write path

`M07MaterializationPageSource` reads the V2 reader with the exact route
(org + artifact id/version + checksum = M08 entry checksum = M07 collection root) and emits bounded
pages (100–500 items). `WriteVectorPage` validates every item (post-mask text checksum, code-point
citation map, 1024 finite L2-normalized float32 values + owner vector checksum, lexical term
ids/weights + owner sparse checksum, vocabulary checksums, profile binding, referenced chunks
present), validates references with the M04 receipt, and commits content + local page receipt in one
transaction. `ReconcileArtifact` promotes the artifact to `VERIFIED` only when all pages are present,
counts match and the owner collection root re-derives (dense/lexical); integrity failures make it
`FAILED_INTEGRITY` and bind it to the manifest so the manifest can never verify.

The worker resumes from the M04 checkpoint and re-offers the last acknowledged page (exact replay is
`UNCHANGED`), so a crash after local commit and before acknowledgment converges with zero duplicates.

## Visibility and search

Only an M04 command whose receipt the M04 port confirms as `COMPLETED`, with the expected prior head
and projection version (CAS), moves current membership; prior current membership becomes
`HISTORICAL`; revoke tombstones. Search requires a reader role and the scope in `data_scopes`; history
pins need `vector-auditor`/`admin`; CONFIDENTIAL/RESTRICTED need the `pii` scope. All predicates
(tenant, vector and chunk membership state, profile, asset/document/type/classification) are SQL;
denials share one payload-free shape.

Dense modes: `EXACT` (oracle, index scans disabled; always the fallback), `HNSW_STRICT_ITERATIVE`
(pgvector ≥ 0.8), `HNSW_BOUNDED_WITH_EXACT_FALLBACK`. Approximate search is used only when
`CapabilityState.hnsw_parity_gate_passed` (setting `layer3_vector_hnsw_parity_gate_passed`) and the
caller did not request `EXACT`; incomplete eligible top-k falls back to exact.

## Configuration

`enable_layer3_vector_runtime` (default false), `layer3_vector_pool_size`, `…_max_overflow`,
`…_page_limit`, `…_writer_role`, `…_reader_role`, `…_hnsw_parity_gate_passed`, `…_hnsw_ef_search`.
With the flag on and no L3-M04 client, `Layer3Composition.vector_status` is `WAITING_FOR_L3_M04`.

## Verified locally (SQLite twin + in-memory M07)

* Lexical A and dense B results equal the M07 evaluation search (ids and scores) on 26 queries over a
  synthetic 391-chunk corpus; consumer-side RRF k=60 reproduces M07's hybrid C.
* 391/391 chunk/dense/lexical rows reconcile and re-derive the M07 collection roots.

Not verified here: pgvector operators, HNSW recall/plans, grants, latency, the locked real 26-query
ground truth. Real-target suites read `DATA_PLATFORM_L3_M02_TEST_DATABASE_URL` (a **disposable**
database; the harness drops and recreates `layer3_vector`) and report BLOCKED otherwise.
