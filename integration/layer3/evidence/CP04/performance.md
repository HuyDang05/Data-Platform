# CP04 — latency (harness only; target BLOCKED)

Date 2026-11-20 · base `6f13afd6` · uncommitted working tree · Windows 11 workstation, Python
3.12.11, SQLite in-memory twin. **These numbers are not CP04 latency evidence**: the SQLite twin
parses each stored vector from JSON and ranks in Python; pgvector is not involved.

`tests/layer3/performance/vector_index/test_cp04_latency.py` — 26 queries × 5 repetitions
(1 cold + 4 warm), top-10, synthetic 391-chunk corpus:

| Mode | cold p50 | cold p95 | warm p50 | warm p95 |
| --- | --- | --- | --- | --- |
| LEXICAL (exact term weights) | 37.4 ms | 48.1 ms | 38.3 ms | 49.6 ms |
| DENSE (exact, Python over SQLite rows) | 419.6 ms | 483.6 ms | 194.0 ms | 522.5 ms |

| Item | Status |
| --- | --- |
| Top-10 p95 ≤ 300 ms on PostgreSQL/pgvector, plans/buffers, HNSW `m`/`ef_construction`/`ef_search`, iterative mode, hardware/network | **BLOCKED** (no real target) |
| HNSW settings prepared | `m=16`, `ef_construction=64` (migration `l3m02_0003`), `ef_search=100` (`layer3_vector_hnsw_ef_search`), strict iterative when pgvector ≥ 0.8 |

The local dense number exceeding 300 ms is a property of the test twin, not a measured PostgreSQL
result; it is reported as-is and not used to claim or deny the target.
