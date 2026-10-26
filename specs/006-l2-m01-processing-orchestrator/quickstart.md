# Quickstart Validation Guide — L2-M01 Processing Workflow Orchestrator

This guide describes the implemented local verification path. The M01 contracts remain DRAFT and
CP-L2-01 remains in progress until the PostgreSQL and real-transport evidence listed below exists.

## Prerequisites

- Python 3.12.11 and the repository `.venv` dependencies installed.
- Existing PostgreSQL/Redis development services when integration tests are selected; do not add a
  new Docker/Kubernetes topology for M01.
- CP-L2-00 canonical fixtures remain available under `integration/layer1/fixtures/`.
- Layer 2 gold MongoDB/Drive fixtures remain available under `integration/layer2/fixtures/gold-v1/`.
- A disposable PostgreSQL database for migration/integration tests. Never target shared or
  production data.

## 1. Validate DRAFT schemas and examples

```powershell
.venv\Scripts\python.exe scripts/verify_contracts.py
.venv\Scripts\python.exe -m pytest tests/layer2/contract/processing_workflow -q --no-cov
```

Expected outcomes:

- all five M01 public examples validate with JSON Schema 2020-12 and format checking;
- the M02/M03 command fixture is constructed from the canonical L1 producer fixture, not a copied
  handoff representation;
- unknown fields/major versions, raw payload keys and secret canaries are rejected;
- producer/consumer schemas agree on command/status correlation, causation, fencing and effect keys.

## 2. Verify framework-free domain and deterministic state machines

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/unit/processing_workflow -q --no-cov
.venv\Scripts\python.exe scripts/check_architecture.py
```

Expected outcomes:

- every legal run/step transition succeeds and every illegal/terminal transition is rejected;
- 100 repeated event/control deliveries create one semantic outcome;
- MongoDB and Drive fixtures generate their exact snapshot DAGs;
- changing default policy after sealing does not change snapshot checksum;
- domain imports no FastAPI, SQLAlchemy, Celery or provider SDK, and M01 imports no Layer 1 internal.

## 3. Verify independent migration ownership

```powershell
.venv\Scripts\python.exe -m alembic -c alembic-layer2.ini upgrade head
.venv\Scripts\python.exe -m pytest tests/layer2/integration/processing_workflow/test_migrations.py -q --no-cov
```

Run once against an empty disposable database and once from the prior empty Layer 2 head. Repeat
`upgrade head` to prove idempotency.

Current evidence includes exact-head/history checks and offline PostgreSQL DDL generation only.
Do not run the configured connection against a shared/remote database. Fresh and repeated live
PostgreSQL migration verification is still required before CP-L2-01 can pass.

Expected outcomes:

- head is exactly `l2m01_0001` in `layer2_processing.alembic_version_layer2`;
- only `layer2_processing.m01_*` objects are created;
- foundation and Layer 1 heads/tables are unchanged;
- unknown/divergent heads fail closed;
- operational rollback preserves semantic keys, snapshots, run lineage, audit and effect receipts.

## 4. Exercise CP-L2-01 local orchestration matrix

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/integration/processing_workflow -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_01.py -q --no-cov
```

Required scenarios:

1. canonical L1 MongoDB publication → one run → M02 command → M04 dependency;
2. canonical Drive PDF/DOCX/TXT publication → one run → M03 commands → M04 dependencies;
3. 100 event deliveries, same/different transport IDs → one original run;
4. unsupported major/data kind/MIME, bad binding, missing/ineligible asset, inactive reference →
   quarantine and zero command;
5. crash after state commit, publish, external effect and status commit boundaries → checkpoint
   resume and zero duplicate effect;
6. lease expiry → higher fencing token; old-token status cannot commit;
7. pause/resume/cancel command redelivery and expected-revision races;
8. terminal replay → new run identity, same snapshot/effect keys and original lineage.

Fixture consumers acknowledge contracts only. Passing this matrix does not implement M02/M03.

## 5. Exercise CP-L2-02 boundary without claiming M04 completion

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/e2e/checkpoints/test_cp_l2_02_boundary.py -q --no-cov
```

Expected outcomes:

- an M04 contract fixture returns immutable artifact references only;
- sealed rules activate/skip M05/M06/M07 deterministically;
- M08 is not dispatched until every activated branch succeeds;
- M01 never reads normalized records or decides quality/publication.

Keep CP-L2-02 `NOT STARTED`/`PENDING` until L2-M04 and relevant consumer contracts have their own
approved specifications and executable compatibility evidence.

## 6. Security, recovery and bounded performance

```powershell
.venv\Scripts\python.exe -m pytest tests/layer2/security/processing_workflow -q --no-cov
.venv\Scripts\python.exe -m pytest tests/layer2/performance/processing_workflow -q --no-cov
```

Expected outcomes:

- cross-organization IDs fail closed at intake, control, status and query boundaries;
- secret/content canaries are absent from database, broker messages, audit, logs and projections;
- the 1,000-asset reference fixture reaches durable intake outcome within the specified budget;
- expired leases become recoverable within one lease interval with bounded work.

## 7. Repository gates

```powershell
.venv\Scripts\python.exe -m ruff check src tests scripts
.venv\Scripts\python.exe -m mypy src tests
.venv\Scripts\python.exe -m pytest --basetemp=.tmp/pytest-l2-m01-final -q
git diff --check
```

Required evidence: exact commit, environment, migration heads, fixture checksums, commands/results,
coverage, warnings, skipped/xfail count and remaining live/deferred acceptance.

## Activation rule

Do not add M01 queues, consumers, workers or migration execution to global bootstrap merely because
the implementation tests pass. Activation requires explicit CP-L2-01 approval. Rollback disables
composition/dispatch, lets leases expire and preserves all durable evidence; it never drops or
rewrites committed M01 history.
