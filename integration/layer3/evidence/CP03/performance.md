# CP03 performance evidence

Local diagnostic only; it is not a PostgreSQL or full Quang Huy volume claim.

- Date: 2026-11-20; Windows; Python 3.12.11; SQLAlchemy 2.0.52; in-memory SQLite.
- Worker configuration: synchronous single writer; page sizes 100 and 500; five runs per size.
- Page 100: median 109.686 ms, p95 142.754 ms, peak 1.210 MiB, max 12 SQL statements.
- Page 500: median 1172.225 ms, p95 1333.707 ms, peak 5.855 MiB, max 12 SQL statements.
- Lookup plan: `SEARCH m01_memberships USING INDEX ix_m01_membership_manifest_state
  (organization_id=? AND manifest_id=? AND state=?)`.

Command: `.venv\\Scripts\\python.exe -m pytest tests/layer3/performance/curated_store/test_cp03_budgets.py -q -s --no-cov`.
The constant 12-statement maximum demonstrates no per-item N+1 in this adapter path. PostgreSQL
`EXPLAIN (ANALYZE, BUFFERS)`, network/queue time, concurrent workers and the 21,170/1,390-reference
PoC runs remain blocked on CP00–CP02 and an isolated database.
