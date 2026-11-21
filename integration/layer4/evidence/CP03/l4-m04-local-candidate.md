# L4-M04 local semantic-retrieval candidate

**Recorded**: 2026-11-22 (Asia/Saigon)
**Observed HEAD**: `1a3b373a4575d2c5a7e6e03920606c5efdc87c39`
**State**: local candidate PASS; integration BLOCKED
**Worktree**: dirty, including pre-existing Layer 3 changes and the uncommitted M04 candidate.

## Enabled local lanes

```text
.venv\Scripts\pytest.exe tests/layer4/contract/semantic_retriever
tests/layer4/unit/semantic_retriever tests/layer4/architecture/semantic_retriever
tests/layer4/security/semantic_retriever tests/layer4/integration/semantic_retriever
tests/layer4/performance/semantic_retriever -q --no-cov
```

Result: **79 passed**, zero skipped, zero xfailed. Pytest emitted one managed-workspace warning because
`.tmp/pytest-cache` was not writable; test execution was unaffected.

Additional results:

- M04 Ruff lint: PASS.
- M04 Ruff format check: PASS after local formatting corrections.
- M04 mypy: `Success: no issues found in 21 source files`.
- Architecture checker: `Architecture checks passed`.
- Contract verifier: PASS (`schema_count=70`).
- Local quality fixture records IDs, rank deltas, R@1/R@5/MRR and synthetic approximate recall.
- Local latency fixture covers 50+50 RRF/top-20 plus HYBRID branch call/attempt counts.

## Non-claims and real blockers

This lane uses deterministic public-port fakes and synthetic candidates. It is not real parity,
pgvector, HNSW, locked 391-chunk/26-query corpus, race, or serving-readiness evidence.

- Lexical analyzer/vocabulary preparation and the approved dense BAAI/bge-m3 encoder contract are
  not accepted producer capabilities.
- M08 and L3 have not accepted the complete PRE_RANK obligation/filter mapping and CURRENT
  projection binding required by M04.
- No real PostgreSQL/pgvector target or immutable locked-corpus evidence SHA is available.
- The M01 -> M02 -> M04 -> M07 real slice is consequently blocked.

Therefore L4-CP03, CP05 and CP06 remain **BLOCKED** despite the local candidate PASS.
