# L3-CP04 evidence index — L3-M02 Vector Index

**Status: BLOCKED.** This is a sanitized local candidate pack, not a PASS certificate.

* Revision: base `6f13afd6b293283b91e8ab77986e9b4930bcc1bc`; the M07 V2 + M02 implementation is an
  uncommitted working tree, so no immutable evidence commit exists yet.
* Environment: Windows 11 workstation, Python 3.12.11 via uv, SQLite in-memory twin for M02, the
  real M07 code path in memory with a `TEST_FAKE` 1024-D encoder. No PostgreSQL/pgvector target,
  no L3-M04 runtime, no locked real corpus.
* Fixtures: synthetic documents (`tests/layer3/vector_index_support.py::synthetic_documents`) and
  the M07 contract fixture; no production payload, PII value, credential or real vector is included.

| Record | Content |
| --- | --- |
| [capabilities.md](capabilities.md) | CP00 probe — BLOCKED, exact/term-weight fallback |
| [contracts.md](contracts.md) | CP01 M07 V2 producer/consumer + M02 DRAFT contracts — local PASS |
| [metadata-authority.md](metadata-authority.md) | CP02 L3-M04 dependencies — BLOCKED |
| [gates.md](gates.md) | format/lint/type/architecture/unit/integration/security/e2e/performance/full run |
| [counts-and-roots.md](counts-and-roots.md) | 391 synthetic chunks, owner roots re-derived, zero duplicates |
| [retrieval-quality.md](retrieval-quality.md) | 26-query A/B parity with M07, consumer-only C — local PASS; locked baseline/HNSW BLOCKED |
| [performance.md](performance.md) | latency harness only; ≤300 ms target BLOCKED |

## Remaining external acceptance

1. CP00: disposable PostgreSQL + pgvector (≥ 0.8 for strict iterative HNSW); set
   `DATA_PLATFORM_L3_M02_TEST_DATABASE_URL` and run the BLOCKED lanes (probe, migrations twice,
   grant matrix, exact parity, HNSW Recall@10, p95).
2. CP02: L3-M04 route/reference/checkpoint/completed-receipt/head service implementing
   `M04MetadataClient`.
3. Locked real 391-chunk/26-query fixture and ground truth (A≈0.85, B≈0.62, C≈0.85, C R@5=1.00).
4. Approval to add the `pgvector` Python package (T047) if the native adapter is preferred over the
   in-repo `Vector1024` type; opt the M02 head into the supported set after CP00.
5. An immutable commit and a full-gate rerun on it.
