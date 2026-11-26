# Layer 3 checkpoint status

> **Historical record of formal status, as of the dates written below** (noted 2026-11-26). A `DRAFT`,
> `BLOCKED` or `PENDING` entry means that formal evidence was not produced, not that the code is missing.
> Current behaviour: [system-overview](../../architecture/system-overview.md). Links to `evidence/`
> folders refer to files removed on 2026-11-24 (read them from git history, commit `aaefcdba`).

Evidence date: 2026-11-20. Workspace base commit:
`4ffec4c404de9233f8d88182b7d67c831ba16174`. The implementation is an uncommitted working tree,
so this hash is not an immutable implementation evidence commit.

| Checkpoint | Status | Evidence / blocker |
| --- | --- | --- |
| L3-CP00 | BLOCKED | Migration/configuration code exists; no isolated PostgreSQL capability lane was supplied. The configured Supabase pooler was not mutated. |
| L3-CP01 | DRAFT | M08 and M04/M05/M06 additive contract suites pass locally; external owner acceptance is outstanding. |
| L3-CP02 | BLOCKED | L3-M04 implementation and local contract/unit/security lanes exist, but no disposable PostgreSQL migration/race/recovery run or immutable evidence commit is available. See `evidence/CP02/README.md`. |
| L3-CP03 | BLOCKED | M01 local suites pass, but CP00–CP02, real PostgreSQL migration/grants and an immutable evidence commit are missing. Full-repo coverage is 78.70%, below 85%. |
| L3-CP04 | BLOCKED | L3-M02 vector index implemented in the uncommitted working tree (base `6f13afd6`): M07 V2 reader + M02 DRAFT contracts, local unit/contract/integration/security/e2e suites pass on the SQLite twin, A/B equal the M07 evaluation search. Blocked by CP00 (no disposable PostgreSQL/pgvector: HNSW, grants, latency), CP02 (no L3-M04), the locked real 391-chunk/26-query fixture and an immutable evidence commit. See `evidence/CP04/README.md`. |
| L3-CP05 | BLOCKED | L3-M03 local contracts/domain/application/worker/security are implemented and the full no-coverage suite passes (1426 passed, 14 skipped). Blocked by CP00 Neo4j capability/migration/read lanes, CP02 M04 authority, both real paths, latency/isolation evidence, full Ruff/mypy baseline failures and an immutable commit. See `evidence/CP05/README.md`. |
| L3-CP06 | BLOCKED | Local M04 lineage/L4/L5/security surfaces exist, but real Mongo/Drive/M01/M02/M03/Neo4j rebuild and fixed-fixture performance evidence is unavailable. See `evidence/CP06/README.md`. |

CP03, CP04 and CP05 must not be promoted from the checked task count. Re-evaluate only after isolated data-store
URL, L3-M04 runtime, exact committed revision and full gate results are available.
