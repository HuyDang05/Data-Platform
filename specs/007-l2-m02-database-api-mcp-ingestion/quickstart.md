# Quickstart Validation Guide — L2-M02 Database, API & MCP Ingestion

This guide validates the implemented local M02 baseline. It does not promote its DRAFT contracts
or mark CP-L2-01 PASS.

## Prerequisites

- Python 3.12.11 and repository `.venv` dependencies.
- A disposable PostgreSQL database for M02 migration/persistence tests.
- Existing M01 DRAFT command/status contracts and canonical Layer 1 manifest fixture.
- Completed Layer 1 structured-reader convergence: bound keyset cursor, BSON-safe page, byte bound,
  provider observation and current reference authorization.
- A non-production MongoDB Atlas test project with least-privilege read-only credentials, one
  reviewed database/collection and revocation control.
- M02-owned disposable local content directory for local checkpoint tests. It is not Layer 3.

Never point migration/destructive acceptance commands at shared or production data.

## 1. Validate design contracts

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/contract/database_api_mcp_ingestion -q --no-cov
.venv\Scripts\python.exe scripts/verify_contracts.py
```

Expected outcomes:

- all M02 schemas/examples validate under JSON Schema Draft 2020-12 and runtime Pydantic parity;
- unknown fields/majors and prohibited raw/secret fields fail closed;
- shared M01 command → M02 and M02 status → M01 fixtures agree;
- M04 protocol fixture resolves only `RawEnvelopeBatchReferenceV1` through the M02 reader;
- no raw envelope appears in M01 command/status/outbox fixtures.

## 2. Prove blocking owner-contract convergence

```powershell
.venv\Scripts\python.exe -m pytest tests/layer1/contract/test_l1_l2_contract_bridge.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/contract/database_api_mcp_ingestion/test_layer1_reader_compatibility.py -q --no-cov
```

Required evidence:

1. Layer 1 emits an opaque integrity-bound `_id` keyset cursor, not an offset.
2. The producer enforces record and raw-BSON byte limits before returning a page.
3. Records/checksum preserve BSON types and provider observation metadata.
4. Every call checks current reference/capability/published scope.
5. M01 recovery command carries the last committed M02 checkpoint and a higher fence while keeping
   semantic effect identity.

If any item is absent, stop. M02 must not add internal Layer 1/M01 access as a workaround.

## 3. Verify framework-free BSON and domain rules

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/unit/database_api_mcp_ingestion -q --no-cov
.venv\Scripts\python.exe scripts/check_architecture.py
```

Expected outcomes:

- every supported BSON type round-trips without type/value loss;
- int32/int64/double/Decimal128, negative zero, binary subtypes and arrays have golden checksums;
- recursive field reordering preserves checksum; array reordering changes it;
- Code/deprecated/malformed/duplicate-key BSON fails without partial output;
- binding/cursor/record/batch identities and session/checkpoint transitions are deterministic;
- domain/application import no PyMongo, SQLAlchemy, Celery, Layer 1/M01/M04 internals or Layer 3.

## 4. Verify M02 migration and persistence

```powershell
.venv\Scripts\python.exe -m alembic -c alembic-layer2.ini upgrade head
.venv\Scripts\python.exe -m pytest tests/layer2/integration/database_api_mcp_ingestion/test_migrations.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/integration/database_api_mcp_ingestion/test_persistence.py -q --no-cov
```

Run on an empty disposable database and from exact prior head `l2m01_0001`; repeat `upgrade head`.

Expected outcomes:

- exact head is `l2m02_0001`; only `layer2_processing.m02_*` objects are added;
- tenant-first uniqueness, semantic batch key, immutable checkpoints/receipts and CAS/fencing hold;
- SQL metadata contains no raw document, credential or Atlas URI;
- M01 tables remain untouched and no cross-module foreign key exists.

## 5. Exercise content visibility and crash matrix

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/integration/database_api_mcp_ingestion/test_content_visibility.py -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_01_m02_recovery.py -q --no-cov
```

Inject faults before stage, after stage/before SQL, during SQL, after SQL/before publish and after
publish/before acknowledgement. Required result: one visible batch receipt and checkpoint advance,
zero duplicate downstream effects and only bounded invisible orphan cleanup.

Deliver the same command and semantic batch 100 times. Same identity/digest returns prior outcome;
same identity/different digest quarantines with zero state overwrite.

## 6. Exercise deterministic fixtures and drift

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_01_m02_local.py -q --no-cov
```

Required fixtures:

- customers, orders and tickets/complaints from the Layer 2 gold corpus;
- all supported BSON scalars/nested arrays/documents;
- field added/removed, type changed and mixed shape;
- stale/foreign cursor; wrong tenant/source/config/manifest/reference/asset/adapter;
- timeout, permission denied, unavailable source, payload limits, unsupported BSON and partial page.

Raw documents must be unchanged. Drift evidence contains paths/types/counts only.

## 7. Run live MongoDB Atlas acceptance

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/integration/database_api_mcp_ingestion/test_atlas_acceptance.py -q --no-cov
```

Use explicit environment gating and record the Atlas project/database/collection by safe fixture
identity, never URI/credential material. Prove:

1. exact published collection read and another collection denied;
2. `_id` keyset traversal across multiple bounded pages with no duplicate record IDs;
3. declared batch-observation behavior under controlled inserts/updates;
4. reference revoke between pages prevents the next provider call;
5. least-privilege permission denial and timeout classifications;
6. checkpoint resume after worker restart.

A skipped live test is recorded as LIVE PENDING and cannot support CP-L2-01 PASS.

## 8. Security and bounded performance

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/security/database_api_mcp_ingestion -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/performance/database_api_mcp_ingestion -q --no-cov
```

Expected outcomes:

- cross-tenant command/read/checkpoint/status attempts are non-disclosing failures;
- raw/secret/Atlas-URI canaries are absent from SQL metadata, broker, status, logs, metrics, audit
  and errors;
- 500/1,000-record and 8/16/24/32 MiB boundaries are deterministic and memory-bounded;
- 99% of bounded batches reach durable output or a classified outcome within 30 seconds under the
  agreed acceptance workload.

## 9. Repository gates and evidence

```powershell
.venv\Scripts\python.exe -m ruff check src tests scripts migrations
.venv\Scripts\python.exe -m mypy src tests
.venv\Scripts\python.exe -m pytest --basetemp=.pytest-l2-m02-final -q
git diff --check
```

Evidence records exact commit, branch/tree state, environment, Layer 2 migration head, contract and
fixture checksums, Atlas safe scope, commands/results, coverage, warnings, skips/xfails and all
remaining live/deferred acceptance.

## Activation and rollback

- Do not add M02 consumers/workers/migration execution to global bootstrap merely because local
  tests pass. Activation requires explicit CP-L2-01 evidence approval.
- Rollback disables module composition and new reads, lets leases expire, preserves committed
  receipts/content/checkpoints and uses a forward corrective migration.
- Do not delete content/checkpoints or reset cursors to recover. Orphan cleanup touches only
  unreferenced staged content older than the configured safety window.
