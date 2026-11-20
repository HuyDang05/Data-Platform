# Quickstart Validation Guide: L3-M02 — Vector Index

This guide is for the future implementation. It does not claim M02 or CP04 currently passes.

## 1. Prerequisites

- Record exact commit and clean/dirty worktree state.
- Use repository Python 3.12.11/uv environment.
- CP00–CP03 evidence exists: target PostgreSQL/pgvector capability, M07 V2 reader, M08/M04 route,
  M04 reference/checkpoint/receipt/head authority and preceding Layer 3 gates.
- Use a disposable PostgreSQL/Supabase target via approved secret references; never print DSNs/tokens.
- Lock organization, manifest IDs/checksums, M07 profile/vocabulary/query-set roots, 391 expected chunks
  and 26-query ground truth before running.

## 2. Design contract preflight

```powershell
uv run python -c "import json,pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('specs/015-l3-m02-vector-index/contracts').glob('*.schema.json')]"
```

After implementation:

```powershell
uv run python scripts/verify_contracts.py --json
uv run pytest --no-cov -m contract tests/layer2/contract/chunking_embedding/test_l3_materialization_reader_v2.py
uv run pytest --no-cov -m contract tests/layer3/contract/vector_index
```

Expected: exact post-mask/dense/lexical payloads round-trip; roots/checksums are reproducible; wrong
tenant/version/profile/checksum and unknown major fail closed; M07 V1 consumers remain unchanged.

## 3. Static and architecture gates

```powershell
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py --json
uv run pytest --no-cov -m architecture tests/layer3/architecture
```

Expected: domain is framework-free; M02 imports M07/M04 only through public packages; no Layer 2/
catalog SQL access; Layer 4 has no physical-index import; current M01 behavior is unchanged.

## 4. CP00 pgvector capability probe

Run the guarded implementation probe against the disposable target and capture sanitized output:

1. PostgreSQL and `vector` extension versions.
2. Create/read `vector(1024)` and exact cosine result.
3. Create/use cosine HNSW and record plan.
4. Detect `sparsevec`; validate representative nnz and zero→one-based term mapping.
5. Detect iterative-scan settings and migration/index privileges.

If unavailable, report the capability/fallback as `BLOCKED`, `EXACT`, or `TERM_WEIGHT`; do not claim
HNSW/sparse support from documentation alone.

## 5. Migration, role and integration validation

Run the implementation's module-owned migration twice on a fresh database. Assert:

- `layer3_vector` and `alembic_version_l3_m02` are independent;
- migrator/writer/reader grants are minimal and cross-schema writes fail;
- Layer 4 cannot read base vectors/payload refs or perform DML;
- forward corrective migration preserves history.

```powershell
uv run pytest --no-cov -m integration tests/layer3/integration/vector_index
uv run pytest --no-cov -m security tests/layer3/security/vector_index
```

SQLite/local fakes cannot prove vector operators, HNSW, filtering or grants; external unavailability is
a blocker, not a fake PASS.

## 6. Domain/application scenarios

```powershell
uv run pytest --no-cov -m unit tests/layer3/unit/vector_index
```

Required scenarios: 1024/finite/norm/checksum/profile validation; one-byte corruption; lexical
term/weight/vocabulary fidelity; masked text/citation code-point round trip; page replay/conflict;
membership/CAS/revoke; authorization/filter selection; no BM25/RRF behavior in M02.

## 7. CP04 end-to-end scenarios

```powershell
uv run pytest --no-cov -m e2e tests/layer3/e2e/checkpoints/test_cp04_vector_index.py
```

### A — Materialize locked corpus

Route exact M08 `CHUNK_SETS`/`EMBEDDING_SETS`, page through M07 V2, verify/write and reconcile.
Expected: 391/391 chunks and expected A/B vectors/profiles/citations match counts/roots/checksums.

### B — v1 PARTIAL to v2

Materialize every published v1 entry/omission, then v2 additions/removals and activate completed head.
Expected: removed chunks absent current, explicit v1 pin traceable, omissions never indexed.

### C — crash/replay/conflict

Fail after local page commit before M04 acknowledgment, resume, replay, then send conflicting checksum.
Expected: duplicates=0, equal final roots, no partial search, conflict preserves prior data.

### D — security/filtering

Exercise tenant, role, history, classification and filter-aware eligible top-k cases.
Expected: deny matrix passes; no PII/vector/secret leakage; eligible hits are not lost by post-filtering.

## 8. Locked 26-query parity and performance

```powershell
uv run pytest --no-cov -m performance tests/layer3/performance/vector_index
```

Run A lexical exact, B dense exact, B HNSW candidate and consumer-only C/RRF `k=60`. Capture per query:
IDs, ranks, scores/diffs, R@1/R@5, dense Recall@10, filter eligible count and selected path. Keep locked
baselines A≈0.85, B≈0.62, C≈0.85 and C R@5=1.00. HNSW requires Recall@10≥0.99 and no baseline
regression; otherwise use exact.

Record cold/warm top-10 p50/p95, repetitions, PostgreSQL/pgvector versions, plan/buffers, HNSW settings,
hardware/network and profile/manifest/query-set roots. Compare p95 with ≤300 ms; report misses.

## 9. Full repository and evidence handoff

```powershell
uv run pytest
```

Store redacted outputs under `integration/layer3/evidence/CP04/`; update contract registry,
checkpoints, module README/as-built and [traceability.md](traceability.md). Each PASS must identify exact
commit, environment, command, fixture and result. Skips/placeholders/synthetic-only evidence do not
promote CP04.
