# CP-L2-01 evidence — L2-M01 Processing Workflow Orchestrator

**Recorded**: 2026-10-26 (Asia/Saigon)  
**Repository commit at verification**: `f692b5644e274c7f7e109a2fc69f2f1cddf7746f`  
**Branch**: `main`  
**Working tree**: dirty; this evidence describes the uncommitted L2-M01 implementation.  
**Environment**: Windows, Python 3.12.11

## Honest status

**CP-L2-01: IN PROGRESS — LOCAL IMPLEMENTATION VERIFIED, NOT PASS.**

SpecKit task ledger: **75/85 complete**. Open tasks are T039, T066, T067, T072, T073, T075,
T076, T078, T079 and T080; they remain unchecked in `tasks.md` rather than being inferred from
passing local smoke tests.

The framework-free contracts, state machines, use cases, local composition, protocol consumers,
database metadata and forward migration are executable locally. The global bootstrap remains
closed. This evidence does not prove the PostgreSQL-backed repository path, a fresh/repeated live
PostgreSQL upgrade, an at-least-once broker, or live M02/M03 consumers. Therefore CP-L2-01 is not
promoted to PASS.

## Contract and fixture identity

- Canonical L1 producer fixture:
  `integration/layer1/fixtures/l1-manifest-published-producer-v1.json`, SHA-256
  `8efff16de0010bb2e8eff52859389d5a4a89d2a1cc253d3a6b8d2e6423d25e9d`.
- Layer 2 gold fixtures:
  - Drive DOCX: `5b466d38119a74363b9fe15e51df2d52f649f85700009dd513686484e33d95df`
  - Drive PDF: `a2cdadc2d74bbe02925755fff92767eaf15ba35b271363fbcd42a3febc1bebdb`
  - Drive TXT: `1d49eeada4c5a4e0756bd6c44f5b58d66802f4d2d0957644059ffd5f37fe9a0a`
  - MongoDB documents: `d03c8e6fc2f52b88ac702e7e71ccdabc6340a7779bc089a77b2421faf2402d19`

M01 consumes the L1 envelope/reference/asset models through
`data_platform.layer1.contracts.v1`. Step messages contain references and workflow context only;
they do not contain provider documents, file bytes or credentials.

## Verification results

| Command | Result |
| --- | --- |
| `python scripts/verify_contracts.py` | PASS; reviewed/runtime schemas verified |
| `python scripts/check_architecture.py` | PASS; no violations |
| `python -m ruff check src tests scripts migrations/layer2/env.py migrations/layer2/versions/l2m01_0001_processing_workflow.py` | PASS |
| `python -m mypy src tests` | PASS; 615 source files |
| `python -m pytest tests/layer2 tests/architecture/test_boundaries.py --no-cov -q` | PASS; 76 tests, 0 skipped, 0 xfailed, 1 cache warning |
| `python -m pytest -q` | PASS; 554 tests, 0 skipped, 0 xfailed, 3 warnings; repository coverage 85.75% |
| domain/application coverage report | PASS; 91% branch-aware coverage |
| `python -m alembic -c alembic-layer2.ini heads` | PASS; `l2m01_0001 (layer2_processing) (head)` |
| `python -m alembic -c alembic-layer2.ini history` | PASS; `<base> -> l2m01_0001` |
| `python -m alembic -c alembic-layer2.ini upgrade head --sql` | PASS; PostgreSQL DDL generated offline |

The pytest cache warning is an existing permission failure for `.tmp/pytest-cache`; isolated
`--basetemp` directories were used and no test was skipped or xfailed. The two other repository
warnings are upstream Starlette/httpx deprecations.

## Locally demonstrated behavior

- Canonical intake validates versions, bindings, reference state/capability and eligible assets.
- Transport redelivery and semantic redelivery resolve to one original run.
- MongoDB assets seal an M02 → M04 DAG; Drive PDF/DOCX/TXT assets seal an M03 → M04 DAG.
- M05/M06/M07 activation and M08 gating are represented by an immutable workflow snapshot.
- Pause, resume, cancel, terminal replay, leases, fencing, retry categories and reference expiry
  are exercised without reading business payloads.
- A 1,000-asset snapshot produces 6,000 reference-only nodes within the local five-second budget.
- Module-local workers are inert without both capability/checkpoint gates, and Layer 2 remains
  absent from `src/data_platform/bootstrap.py`.

Protocol consumers under `tests/layer2/fixtures/processing_workflow/` are deterministic fixtures,
not M02–M08 business implementations and not evidence of downstream correctness.

## Blocking evidence before PASS

1. Implement and verify the complete PostgreSQL repository adapter for all M01 ports; current
   executable orchestration composition uses the in-memory checkpoint store, while SQL support is
   limited to metadata, the unit-of-work shell and compare-and-set primitives.
2. Run `l2m01_0001` against a disposable PostgreSQL database from an empty Layer 2 state, repeat
   `upgrade head`, verify exact object ownership/constraints, and exercise failure preservation.
   The configured database points to a remote persistent service; applying this forward-only
   migration was intentionally not authorized.
3. Prove inbox/state/outbox atomicity, uniqueness and recovery on PostgreSQL, including concurrent
   writers and effect-receipt conflicts.
4. Prove lost-acknowledgement and crash boundaries against the real at-least-once transport.
5. Replace M02/M03 protocol fixtures with separately owned, versioned consumer compatibility
   evidence when those modules are implemented.

CP-L2-02 remains `NOT STARTED`; its boundary fixture does not prove M04 correctness.
