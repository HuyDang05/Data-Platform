# CP04 — retrieval quality (local parity; locked baseline BLOCKED)

Date 2026-11-20 · base `6f13afd6` · uncommitted working tree.

## Local parity with the M07 evaluation search (synthetic 391-chunk corpus, 26 queries)

`tests/layer3/performance/vector_index/test_cp04_retrieval_quality.py::test_a_b_parity_with_m07_and_consumer_owned_c`
— PASS.

| Mode | Comparison | Result |
| --- | --- | --- |
| A lexical (M02 exact term-weight dot product) | ids and order equal M07 `SearchChunks` LEXICAL; score diff ≤ 1e-5 | 26/26 equal |
| B dense (M02 exact cosine, SQLite oracle) | top-10 ids equal M07 DENSE; score diff ≤ 1e-5 | 26/26 equal |
| C hybrid | computed **in the test consumer** with RRF k=60 from A and B | equals M07 HYBRID top-10, 26/26 |

M02 contains no RRF/fusion code (`test_m02_contains_no_hybrid_or_rrf_behavior`). Additionally, five
fixture queries on the small corpus match M07 LEXICAL exactly (`test_search_lexical.py`).

## Locked real baseline and HNSW

| Item | Status |
| --- | --- |
| Locked 26-query ground truth, A R@1≈0.85 / B≈0.62 / C≈0.85 / C R@5=1.00 | **BLOCKED** — locked real corpus/ground truth not available here |
| Exact vs HNSW per-query rank/score diff, Recall@10 ≥ 0.99 | **BLOCKED** — needs PostgreSQL/pgvector (CP00) |
| Fallback decision | `EXACT` (parity gate not passed; `layer3_vector_hnsw_parity_gate_passed=false`) |

No ground truth, query or baseline was changed.
