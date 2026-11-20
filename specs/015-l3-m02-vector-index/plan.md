# Implementation Plan: L3-M02 — Vector Index

**Branch**: `015-l3-m02-vector-index` | **Date**: 2026-11-20 | **Spec**: [spec.md](spec.md)

## Summary

Implement one Layer 3 owning module, `vector_index`, that materializes only exact M07
`CHUNK_SETS` and `EMBEDDING_SETS` selected by an M08 published manifest and routed by L3-M04.
The module stores immutable chunk/citation/profile/vector versions plus manifest membership, exposes
a bounded idempotent `VectorWritePortV1`, and gives Layer 4 independent read-only lexical/dense
top-k through `VectorSearchPortV1`. It does not run M07, recompute BM25, perform RRF, select a
manifest head or expose a business HTTP API.

Delivery is contract-first. M07 first adds an owned V2 materialization reader returning exact post-mask
text, dense bytes/rows and lexical rows/profile/vocabulary through public contracts. M02 owns schema
`layer3_vector`, an independent migration chain and restricted roles. Exact cosine is the dense oracle;
`vector(1024)` HNSW is activated only after CP00 capability and CP04 parity gates. Lexical retains M07
term IDs/weights in a portable term-weight model; `sparsevec` is an acceleration projection only when
the target extension and every row satisfy verified limits.

## Constitution check

### Pre-design gate

- [x] **One owning module**: `data_platform.layer3.vector_index` owns vector storage/search; M04
  remains owner of registry, checkpoint, receipt and current head.
- [x] **Contract first**: DRAFT write/search/visibility schemas and the required M07 V2 boundary
  precede domain or persistence work.
- [x] **Framework-free domain**: identity, checksum, profile, membership and parity rules do not import
  SQLAlchemy, pgvector, Pydantic adapters or workers.
- [x] **Public boundaries only**: M07/M08/M04/L4 use versioned public ports; private M07 stores and
  Layer 2 SQL are forbidden.
- [x] **Explicit data ownership**: only M02 writes `layer3_vector`; its migrations/roles are isolated.
- [x] **Secure/recoverable**: organization is on every key/query; retries are bounded/idempotent;
  errors/evidence are safe and redacted.
- [x] **Evidence gates**: contract, architecture, security, migration, replay, parity, 26-query and
  CP04 evidence are mapped in [traceability.md](traceability.md).

**Gate result**: PASS. Implementation remains blocked until M07 V2 and CP00–CP03 dependencies have
executable evidence.

### Post-design gate

- [x] Stable identity, immutable version, membership and current projection are separate.
- [x] M02 cannot activate current membership without an M04 `COMPLETED` receipt/head command.
- [x] M07 remains owner of masking, dense generation/normalization and lexical BM25/profile data.
- [x] Exact scan is the oracle; HNSW/sparse acceleration cannot weaken correctness gates.
- [x] Rollback is forward-corrective, preserves history and can disable acceleration/runtime.

**Post-design result**: PASS. No `NEEDS CLARIFICATION` remains. Unknown external capabilities are
blocking probes with exact fallbacks, not assumptions.

## Technical context

**Runtime/dependencies**: Python 3.12.11; Pydantic 2.13.5; SQLAlchemy 2.0.52; psycopg 3.3.5;
Alembic 1.19.2; Celery 5.6.3/Redis. Add/pin the official Python `pgvector` adapter during
implementation after compatibility verification. PostgreSQL/vector extension versions are CP00 probes;
the repository currently has no pgvector package.

**Storage/migration namespace**: Supabase PostgreSQL schema `layer3_vector`; module-owned migration,
writer and read-only Layer 4 roles; `migrations/layer3/vector`; version table
`layer3_vector.alembic_version_l3_m02`. No write/join into Layer 2, M01 or M04 schemas.

**External systems**: M08 manifest content arrives through M04; proposed M07
`ChunkEmbeddingMaterializationReaderV2` supplies exact payloads; M04 supplies reference validation,
checkpoint and visibility. Layer 4 consumes `VectorSearchPortV1`. M02 calls no source provider or
private artifact store and does not reuse M07 evaluation search.

**Performance budgets**: pages 100–500; zero duplicates; 100% checksum/profile/citation coverage;
top-10 p95 ≤300 ms on 391 chunks with cold/warm separated; approximate Recall@10 ≥0.99 and no locked
baseline regression. Evidence records manifest/profile/query roots, versions, plan, settings, hardware
and repetitions.

**Compatibility strategy**: keep M07 V1 unchanged and introduce V2 because bytes/set/lexical semantics
are new. M02 ports start DRAFT V1; required identity/root/scoring/visibility changes require V2.
Unknown majors fail closed. Manifest discovery stays an M08/M04 dependency.

**Resolved decisions**: [research.md](research.md). Runtime mode is explicit: `EXACT`,
`HNSW_STRICT_ITERATIVE`, or `HNSW_BOUNDED_WITH_EXACT_FALLBACK`.

## Concrete structure

```text
src/data_platform/layer3/vector_index/
├── domain/{identities,chunks,profiles,vectors,membership,integrity,parity,errors}.py
├── application/
│   ├── commands/{write_page,apply_visibility}.py
│   ├── queries/{search_dense,search_lexical,read_chunk}.py
│   └── authorization.py
├── ports/{repositories,reference_validation,search_backend,audit}.py
├── infrastructure/db/{models,repositories,projections,search,runtime}.py
├── public/v1/{common,write,search,visibility}.py
├── composition.py
└── README.md

src/data_platform/layer2/chunking_embedding/public/v2/{materialization,__init__}.py
migrations/layer3/vector/{env.py,script.py.mako,versions/}
tests/layer3/{unit,contract,integration,security,performance}/vector_index/
tests/layer3/e2e/checkpoints/test_cp04_vector_index.py
tests/layer2/contract/chunking_embedding/test_l3_materialization_reader_v2.py
integration/layer3/evidence/CP04/
specs/015-l3-m02-vector-index/
```

Current top-level Layer 3 composition/router/worker is M01-specific and M04 is absent. M02 is added
behind its own capability flag; the existing router is not treated as general M04 implementation.

## Design artifacts

- [research.md](research.md): decisions and official/repo evidence.
- [data-model.md](data-model.md): state, constraints, indexes and transitions.
- [contracts/README.md](contracts/README.md): ownership and compatibility.
- [m07-materialization-reader-v2.schema.json](contracts/m07-materialization-reader-v2.schema.json):
  candidate M07-owned exact payload boundary.
- [vector-write-v1.schema.json](contracts/vector-write-v1.schema.json): exact page write.
- [vector-search-v1.schema.json](contracts/vector-search-v1.schema.json): lexical/dense query.
- [vector-visibility-v1.schema.json](contracts/vector-visibility-v1.schema.json): M04 current projection.
- [quickstart.md](quickstart.md): CP04 validation flow.
- [traceability.md](traceability.md): requirement → code/test/evidence.

## Delivery sequence

### 1. Contract and compatibility

Register DRAFT M02 V1 schemas and M07 V2 candidate; implement M07 exact set/chunk/profile/row/payload
readers with producer/consumer tests while preserving V1. Reconcile M08 collection-root ordering with
set/shard/row/vector checksums. Lock M04 reference/checkpoint/result/visibility handoff.

### 2. Domain

Implement framework-free identity, profile/vocabulary roots, finite dense rows, lexical pairs,
code-point citations, owner/materialized roots, idempotency, membership and parity policies. Test corrupt
bytes/dimensions/norm, duplicate term IDs, cross-tenant references and forbidden transitions.

### 3. Application and ports

Implement `WriteVectorPage`, `ApplyVectorVisibility`, `SearchDense`, `SearchLexical`, `ReadChunk` plus
repository, M04 validation, search backend, authorization and audit ports. Search accepts prepared
vectors/pairs under an exact profile; it never tokenizes raw query text.

### 4. Infrastructure

Create migrations/roles/tables/bulk repositories. Dense is `vector(1024)` with exact cosine always
available and HNSW derived. Lexical term rows are canonical; `sparsevec` uses deterministic M07
zero-based → pgvector one-based mapping only when CP00 proves support and nnz ≤1,000. Tenant/current/
profile/business filters stay inside the database query, not application-only post-filtering.

### 5. Composition/worker

Add M02 capability composition without changing M01 behavior. Composition reads only M07 V2 pages,
validates M04 receipts, writes bounded pages and returns counts/roots. Visibility follows M04 completed
receipt/head. Add no business HTTP route or direct Layer 4 SQL/index access.

### 6. Verification

Run M07 producer/consumer and M02 contract/domain/architecture/migration/integration/security/replay
suites. Run locked 391-chunk/26-query exact A/B; consumer-only C uses RRF `k=60`. Activate approximate
mode only after Recall@10/baseline/filter gates. Real Supabase evidence stays distinct from local tests.

### 7. Evidence

Record exact commit, roots, versions, commands, counts/checksums, plans, HNSW/iterative settings,
latency/resources and security negatives under CP04. Update registry/checkpoints/as-built only from
executable evidence.

## Risks and rollback

| Risk | Prevention/detection | Rollback/recovery |
| --- | --- | --- |
| M07 payload contract missing | V2 contract and round-trip/corruption tests | M02 `NOT_CONFIGURED`; finish V2 then resync |
| M08 root differs from rows | Ordered root tests | Reject artifact; fix owner version; replay |
| pgvector lacks sparse/iterative | CP00 probes | Term-weight lexical and exact dense/filter path |
| HNSW misses filtered/baseline hits | Exact oracle, eligible-count, Recall@10 | Switch to exact; preserve data/evidence |
| Float conversion drifts | Preserve owner bytes/checksums; dimension/finite/norm tests | Reject page; correct adapter; replay |
| Crash before M04 receipt | Local page receipt + M04 checkpoint | Exact replay; current stays unchanged |
| v2 races v1 | M04 lease/fencing and visibility CAS | Audit v1; prevent head regression |
| Cross-tenant leakage | Tenant keys/predicates, restricted roles, negatives | Disable read capability; correct grants/query |
| Migration/index regression | Fresh/repeat tests and forward revisions | Disable acceleration/runtime; roll forward |
| p95 target missed | Cold/warm plans and measurements | Report blocker; retain exact/correctness/security |

No destructive downgrade is planned. Rollback disables M02/acceleration and rolls forward without
deleting history, weakening checks or changing ground truth.
