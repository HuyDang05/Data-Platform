# CP-L2-01 — L2-M02 NoSQL Ingestion evidence

Recorded: 2026-10-27 (planned evidence filename retained).  
Commit: `17ecb7cc1e6b7d85855d2999cce17ee4746e655a`; branch: `main`; tree: dirty,
83 status entries at final capture. Environment: Windows, Python 3.12.11.

## Implemented baseline

- M02 public v1 raw-envelope, batch-reference/read, checkpoint and drift contracts.
- Framework-free lossless tagged BSON domain; stable record/body/batch/content/checkpoint/status
  identities; source and policy binding; non-mutating schema drift.
- M01 command intake/dedupe, fenced ingestion session, one-page read/stage/atomic receipt and
  checkpoint orchestration, resume and committed-only batch retrieval.
- Layer 1 public structured-reader v2 adapter with current-authorization hook.
- Nine tenant-first `layer2_processing.m02_*` SQL tables and revision `l2m02_0001`, extending the
  single Layer 2 lineage from `l2m01_0001`.
- Replaceable local content store, reference-only status outbox, bounded recovery/orphan scanners,
  inert module-local workers and closed global bootstrap gate.

Gold fixture SHA-256:
`197785F4414A9930D77BA29B3EE17AC4105B3B802CE1BFC95D844FEAC3B503A6`.

## Verification results

- `scripts/verify_contracts.py`: PASS.
- `scripts/check_architecture.py`: PASS.
- `alembic -c alembic-layer2.ini heads`: `l2m02_0001 (layer2_processing) (head)`.
- `ruff check src tests scripts migrations`: PASS.
- `mypy src tests`: PASS, 706 source files.
- full `pytest`: 608 passed, 1 skipped, 3 warnings; total coverage 85.34%.
- `git diff --check`: PASS; only Git LF→CRLF notices.

The skip is the explicitly gated live Atlas suite. Warnings are two upstream
Starlette/httpx/anyio deprecations and a pytest cache permission warning under `.tmp`; test
execution used a workspace-local `--basetemp` successfully.

## Safe live scope and blockers

`DATA_PLATFORM_RUN_LIVE_ATLAS` was disabled and `DATA_PLATFORM_TEST_DATABASE_URL` was not
configured. No provider URI, credential or customer data is recorded here. Required remaining
acceptance:

1. approved read-only Atlas fixture proving exact collection, multi-page traversal, mutation
   observation, revoke-between-pages, permission/timeout classification and restart-resume;
2. disposable PostgreSQL migration/repository/CAS/atomic-outbox execution from empty and M01 head;
3. real at-least-once transport redelivery/lost-ack recovery;
4. owner review of the v2 Layer 1 boundary and DRAFT M02 contracts.

## Checkpoint decision

CP-L2-01 is **IN PROGRESS — LOCAL M01+M02 VERIFIED; LIVE ATLAS/POSTGRES/TRANSPORT PENDING**.
Local fixtures, the local content adapter and the M04 protocol consumer do not prove production
storage, M04 normalization or end-to-end production readiness.
