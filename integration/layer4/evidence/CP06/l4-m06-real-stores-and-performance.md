# L4-M06 CP06 real stores and performance

**Status**: BLOCKED - no real-store or production-representative benchmark claim.
**Baseline SHA**: `97f1409830dd8419acde56b6631a02ec7e8a22a2`

The local latency test measures 200 strict DTO validations with cache disabled and a proposed one-second p95 guard. It is a development regression signal, not CP06 evidence.

Candidate command: `.venv\Scripts\python.exe -m pytest tests/layer4/performance/metadata_lineage_retriever/test_local_latency.py -q --no-cov`.

Local verification on 2026-11-22: 73 focused M06 tests passed with 90% focused coverage and all 344 Layer 4 tests passed. The latency check is intentionally classified as a pre-gate.

Missing real evidence includes v1-to-v2 selection, PARTIAL omissions, denied-first-page, catalog-only minimization, dependency failure, midflight revoke/policy drift, real Postgres-backed L3-M04, corpus identity, pins, call counts, cache state, p50/p95, component breakdown, and immutable implementation SHA.
