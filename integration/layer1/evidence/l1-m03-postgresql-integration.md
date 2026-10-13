# L1-M03 PostgreSQL integration evidence

Status: **PARTIAL — migration proof passed; integration gate not complete**

- Observed: 2026-10-12 (Asia/Saigon)
- Base commit: `2ecbd33097464dbb50b3cf01e2c4346c6dd5ce91`
- Environment: Docker Desktop isolated profile `test/l1m03impl`, API port 18083

## Observed migration proof

The isolated stack was created with `scripts/dev.py up --profile test --run-id l1m03impl
--api-port 18083`. Inside its API container, `alembic -c alembic-layer1.ini upgrade head`
successfully advanced `l1m01_0001 -> l1m03_0001`.

Inspection reported `head=l1m03_0001` and exactly 13 `layer1_integration.m03_*` tables. A downgrade
to `l1m01_0001` preserved all seven M01 tables and removed all M03 tables; re-upgrade to
`l1m03_0001` succeeded.

## Missing proof

The current integration tests pass as deterministic/local checks, but the complete PostgreSQL
persistence matrix, concurrent races, fault injection, Celery redelivery, restoration, row/effect
counts, and full M01/M03 atomic publication journey were not executed against the real database.
Therefore T123–T130, T133, and T137 are not complete.
