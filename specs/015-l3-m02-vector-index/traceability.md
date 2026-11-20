# Traceability: L3-M02 — Vector Index

**Status**: IMPLEMENTED LOCALLY (uncommitted working tree on base `6f13afd6`); **CP04 BLOCKED**
**Checkpoint**: L3-CP04 · updated 2026-11-20

Row status legend: **LOCAL PASS** = executable code + passing local tests (SQLite twin / in-memory
M07); **BLOCKED** = needs a real PostgreSQL/pgvector target, L3-M04 or the locked real corpus. No row
is closed as CP04 evidence: local twins, stand-ins and skipped real-target lanes cannot promote CP04.

## Entry gates and ownership boundaries (CP01/CP02 record)

| Gate | Required evidence | Owner | Actual |
| --- | --- | --- | --- |
| CP00 | PostgreSQL/pgvector type/index/settings/role probe | Platform/L3 | BLOCKED — probe implemented (`infrastructure/db/capabilities.py`), no disposable target |
| CP01 | M07 V2 payload/profile reader + M08 exact route | L2-M07/M08 | DRAFT — M07 V2 producer/consumer tests pass; M08 discovery and external acceptance outstanding |
| CP02 | M04 registry, validation, checkpoint, receipt, head | L3-M04 | BLOCKED — L3-M04 absent; M02 consumes it only through fail-closed ports/adapters |
| CP03 | Preceding Layer 3 evidence | Layer 3 | BLOCKED (see `integration/layer3/checkpoints.md`) |
| CP04 | M02 contracts/store/search/security/replay/parity/performance | L3-M02 | BLOCKED — local suites pass; real-target, M04 and locked-corpus lanes blocked |

Ownership: M07 owns masking, chunk/citation, dense model and BM25/profile (read only via
`chunking_embedding.public.v2`); L3-M04 owns route, references, checkpoint, receipt and current head
(M02 never issues receipts or selects `latest`); M02 owns only schema `layer3_vector`; Layer 4 owns
query preparation and RRF. Contract review: `contracts.md` and `metadata-authority.md` under
`integration/layer3/evidence/CP04/`.

## Functional requirements

| Requirement | Code | Tests | Status |
| --- | --- | --- | --- |
| BR01 dense integrity | `domain/dense.py`, `application/materialize_page.py`, `infrastructure/db/models.py` (`vector(1024)`) | `unit/vector_index/test_dense_integrity.py`, `e2e/.../test_cp04_vector_index.py` | LOCAL PASS · pgvector BLOCKED |
| BR02 lexical fidelity | `domain/lexical.py`, `infrastructure/db/lexical_search.py`, M07 V2 `lexical.py` | `test_lexical_fidelity.py`, `test_search_lexical.py`, `performance/.../test_cp04_retrieval_quality.py` | LOCAL PASS |
| BR03 membership search | `domain/membership.py`, `application/apply_visibility.py`, `infrastructure/db/membership.py` | `test_membership.py`, `integration/.../test_visibility_projection.py` | LOCAL PASS · M04 BLOCKED |
| BR04 chunk/citation | `domain/chunks.py`, M07 V2 `chunks.py` + `read_materialization.py` | `test_chunk_citation_fidelity.py`, M07 V2 contract tests | LOCAL PASS |
| BR05 immutable idempotency | `domain/materialization.py`, `domain/canonicalization.py`, `infrastructure/db/repositories.py` | `test_materialization.py`, `contract/.../test_vector_write_v1.py`, `integration/.../test_repositories.py` | LOCAL PASS |
| BR06 recovery/atomic visibility | `application/reconcile_artifact.py`, `workers/tasks.py` | `test_materialization.py`, `integration/.../test_materialization_worker.py` | LOCAL PASS · M04 BLOCKED |
| BR07 filters/authorization | `domain/search.py`, `application/search_common.py`, `infrastructure/db/dense_exact.py` | `test_search_policy.py`, `integration/.../test_exact_search.py`, `security/.../test_isolation.py` | LOCAL PASS · grants BLOCKED |
| BR08 independent A/B | `application/search_dense.py`, `search_lexical.py`, `project_hits.py` | `test_search_lexical.py`, `contract/.../test_vector_search_v1.py` | LOCAL PASS |
| BR09 evidence/boundaries | `application/project_hits.py`, adapters, architecture | `architecture/test_vector_index_boundaries.py`, `security/.../test_redaction.py` | LOCAL PASS |
| BR10 ANN honesty | `ports/search.py` (`CapabilityState`), `infrastructure/db/dense_hnsw.py`, `search_dense.py` fallback | `test_search_dense.py`, `integration/.../test_hnsw_search.py` | fallback LOCAL PASS · HNSW BLOCKED |

## Acceptance criteria

| AC | Evidence | Status |
| --- | --- | --- |
| AC01 | corrupt byte/dim/NaN/norm/profile rejected; 391 rows reconcile | LOCAL PASS (synthetic corpus) |
| AC02 | A/B equal M07, consumer C equals M07 hybrid on 26 queries | LOCAL PASS · locked baseline BLOCKED |
| AC03 | v1→v2 removed chunk absent from current, historical membership kept | LOCAL PASS |
| AC04 | masked text/checksum/citation/classification round trip | LOCAL PASS |
| AC05 | PARTIAL v1 → v2 add/remove, atomic switch, omissions never indexed | LOCAL PASS |
| AC06 | crash after commit/before ack, replay, zero duplicates | LOCAL PASS |
| AC07 | wrong tenant/checksum/missing chunk/profile/incomplete set fail closed | LOCAL PASS |
| AC08 | filtered eligible top-k complete | LOCAL PASS (SQLite) · pgvector BLOCKED |
| AC09 | exact vs HNSW Recall@10, rank/score diff | BLOCKED |
| AC10 | separate A/B, no M02 fusion | LOCAL PASS |
| AC11 | tenant/role/history/classification denials, no leakage | LOCAL PASS · grants BLOCKED |
| AC12 | cold/warm p95 ≤ 300 ms on target | BLOCKED (local harness only) |

## NFR coverage

| Requirement | Verification | Status |
| --- | --- | --- |
| NFR01 bounded work | pages 100–500 (`M07MaterializationPageSource`, `VectorWriteRequestV1` ≤ 500, DB check) | LOCAL PASS |
| NFR02 replay correctness | full re-run → all `UNCHANGED`, identical roots | LOCAL PASS |
| NFR03 integrity/lineage | owner roots re-derived; hits carry manifest/artifact/chunk/citation/evidence | LOCAL PASS |
| NFR04 latency | `performance/vector_index/test_cp04_latency.py` | BLOCKED (twin numbers non-evidence) |
| NFR05 retrieval correctness | exact oracle parity with M07 | LOCAL PASS · locked baseline BLOCKED |
| NFR06 security | deny matrix, redaction, grant statements | LOCAL PASS · real grants BLOCKED |
| NFR07 recoverability | crash-after-commit worker test | LOCAL PASS |

## Contract coverage

| Boundary | Positive | Negative/compatibility | Status |
| --- | --- | --- | --- |
| M08→M04 route | — (M04 absent) | dispatcher rejects non-M07 groups | BLOCKED |
| M07 V2→composition | six operations, root re-derivation | tenant/version/checksum/cursor/payload/profile, corruption, V1 unchanged | LOCAL PASS |
| M04→M02 write/visibility | receipt-confirmed activation | stale/lower head, incomplete receipt, wrong tenant | LOCAL PASS (stand-in) |
| M02→Layer 4 | authorized dense/lexical current/pinned | hybrid, raw text, role/profile/filter/visibility | LOCAL PASS |

Gate commands and results: `integration/layer3/evidence/CP04/gates.md`.
