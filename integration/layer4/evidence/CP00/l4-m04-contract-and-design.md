# L4-M04 CP00 contract and design evidence

**Recorded**: 2026-11-22 (Asia/Saigon)
**Observed HEAD**: `1a3b373a4575d2c5a7e6e03920606c5efdc87c39`
**Specification baseline**: `d6b22672ce6507909dcd849433b5f59c9a441020`
**Evidence class**: local DRAFT contract candidate
**Checkpoint status**: BLOCKED pending producer acceptance

## Contract hashes

- execution schema: `d38d24caec2d431445f65a2e9b2a74c23aa0bd4d9a0af8287984b39a8035d30e`
- result schema: `401a17f2b666a88cda1d7addfa569f8edda95e4cf18c68b55b5d8978f6ceec3f`

## Reviewed decisions

- Lexical and dense preparation stay producer-owned and are injected through public ports.
- CURRENT execution requires an exact manifest, receipt and projection binding.
- Every mandatory filter dimension must have a `SUPPORTED_PRE_RANK` proof before preparation/search.
- M04 returns pointer-only candidates and owns exactly one deterministic RRF (`k=60`).
- M07 consumes fused rank metadata and must not fuse again or reinterpret similarity as confidence.
- Real PostgreSQL/pgvector and producer lanes are not substituted with synthetic or skipped tests.

## Verification

```text
.venv\Scripts\python.exe scripts/verify_contracts.py --json
.venv\Scripts\pytest.exe tests/layer4/contract/semantic_retriever -q --no-cov
```

Results: contract verifier `status=passed`, `schema_count=70`; the contract lane is included in the
79-test local M04 PASS recorded at CP03. No M04 skip or xfail exists.

The lexical/dense preparation owners, M08 PRE_RANK mapping, L3 CURRENT projection binding and real
pgvector target are not accepted/published. These DRAFT contracts are registered for compatibility
review only and do not advertise executable capability or a real checkpoint PASS.
