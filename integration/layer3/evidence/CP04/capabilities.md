# CP04 — CP00 PostgreSQL/pgvector capability record

Date 2026-11-20. Base revision `6f13afd6b293283b91e8ab77986e9b4930bcc1bc`; implementation is an
uncommitted working tree.

| Item | Result |
| --- | --- |
| Target | **None.** `DATA_PLATFORM_L3_M02_TEST_DATABASE_URL` was not provided; the shared Supabase pooler was not touched (no extension creation, DDL or grant was attempted). |
| PostgreSQL version | not measured |
| `vector` extension version | not measured |
| `vector(1024)` / cosine `<=>` | not measured |
| HNSW cosine (`vector_cosine_ops`) | not measured |
| `sparsevec` + nnz ≤ 1000 | not measured (local corpus max nnz per row = 62, so the limit is not the constraint) |
| `hnsw.iterative_scan = strict_order` | not measured |
| Schema CREATE / role privileges | not measured |

**Status: BLOCKED.** Selected runtime mode without a probe: `EXACT` dense, term-weight lexical
(`CapabilityState.selected_dense_mode` returns `EXACT` whenever the parity gate is not passed).

Probe implementation: `src/data_platform/layer3/vector_index/infrastructure/db/capabilities.py`
(`probe_capabilities`, runs in a rolled-back transaction). Executable lane:
`tests/layer3/integration/vector_index/test_pgvector_capabilities.py::test_real_target_probe_records_versions_and_capabilities`
— skipped with `BLOCKED: no disposable PostgreSQL/pgvector target (CP00)`.

To unblock: provide a disposable PostgreSQL ≥ 15 with pgvector (≥ 0.8 for strict iterative HNSW),
export `DATA_PLATFORM_L3_M02_TEST_DATABASE_URL`, then run
`uv run pytest --no-cov -m "integration or security or performance" tests/layer3 -k vector` and record
the sanitized `CapabilityReport.as_dict()` here.
