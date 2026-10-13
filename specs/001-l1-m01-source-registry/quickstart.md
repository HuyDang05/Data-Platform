# Quickstart Validation — L1-M01

This is the post-implementation validation guide. M01 is implemented and testable module-locally,
but it is not mounted in the global runtime and its real-PostgreSQL proof remains incomplete. A
local deterministic pass must not be reported as completion of the PostgreSQL-backed gates.

## Prerequisites

- Python 3.12.11 and uv 0.12.7 for the local deterministic gates.
- A reachable PostgreSQL test instance (Docker Compose is one option, not a requirement) only for
  the environment-backed persistence, migration, atomicity, and concurrency gates.
- Wave S2-reviewed contracts and CP00 evidence.
- Layer 1 migration head containing `l1m01_0001`.
- Test profile with deterministic owner/credential/M02/M03 fakes and no provider endpoint access.

## Static and contract gate

```powershell
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py
uv run python scripts/verify_contracts.py
uv run pytest tests/layer1/contract/source_registry tests/layer1/unit/source_registry
```

Expected: strict schemas/examples validate; unknown source fields/major versions fail; domain has no framework imports; no M02/M03 internal import exists.

## Fresh migration gate

`migration-check` below is a local static Alembic topology check. The PostgreSQL migration test is
an environment-backed gate and may be deferred without blocking the local deterministic suite; if
deferred, T090 and the dependent T097 must remain unchecked.

```powershell
uv run python scripts/dev.py migration-check
uv run pytest tests/layer1/integration/source_registry/test_migration_from_empty.py --no-cov
```

Expected: foundation head remains compatible; Layer 1 head is the reviewed M01 head; only M01-owned tables/constraints/indexes appear in `layer1_integration`.

## Business scenarios

The checked-in integration tests currently exercise deterministic adapters, SQL shape, and
module-local behavior. They do not substitute for the real-PostgreSQL transactions and races
required by T089-T092.

```powershell
uv run pytest tests/layer1/integration/source_registry -m integration --no-cov
uv run pytest tests/layer1/security/source_registry -m security
uv run pytest tests/layer1/e2e/checkpoints/test_cp01_m01_lifecycle.py -m e2e --no-cov
```

CP01 must demonstrate:

1. Create valid PostgreSQL source → source/config v1 DRAFT, no provider/secret call.
2. Equal idempotent replay → same IDs and no duplicate audit/outbox; changed request → 409.
3. Secret-bearing DSN or wrong-type field → 422 and no partial mutation.
4. Fake M03 exact-version success + enabled adapter → publish ACTIVE/PUBLISHED.
5. Create v2 DRAFT → v1 remains PUBLISHED.
6. Stale ETag → 412 with no overwrite.
7. Disable → 202, source DISABLED, correlated revoke intent PENDING.
8. Fake M03 outcome → correlated REVOKED observation without M03 database access.
9. Archive with one-time confirmation → ARCHIVED; reuse/mutation rejected; history/audit preserved.
10. Cross-organization/unauthorized queries do not disclose existence; secret scan finds no fixture value.

## Full repository gate

```powershell
uv run python scripts/dev.py quality
uv run python scripts/dev.py verify
```

Expected evidence paths are assigned in [traceability.md](traceability.md). Do not enable M01 in `bootstrap.py` until CP01 is reviewed.

