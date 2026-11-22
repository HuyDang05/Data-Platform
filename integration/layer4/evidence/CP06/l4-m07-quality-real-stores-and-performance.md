# L4-M07 CP06 quality, real stores, and performance evidence

**Status**: BLOCKED; local quality candidate only.

## Completed local gates

- Focused M07 suite: 33 passed, 0 skipped, 89.32% branch coverage.
- Layer 4 regression: 377 passed.
- Full repository tests: 1958 passed, 14 skipped, 0 test failures.
- Full Ruff: passed.
- M07 mypy: passed for 27 source files.
- Contract verifier: passed with 70 schemas.
- Local 100-replay performance test: passed; it is not a real p50/p95 service measurement.

## Blocking gates

- Full repository coverage is 80.19%, below the required 85%; the full pytest command therefore
  exits non-zero despite all executed tests passing.
- Full mypy has 9 pre-existing errors in Layer 2, Layer 5, and `bootstrap.py`; M07 itself is clean.
- Four real modalities, CURRENT/PINNED v1→v2, revoke/policy race, PARTIAL manifests, real outages,
  real M08 POST, leak scan, and compose/POST p50/p95 were not available on one immutable SHA.
- The candidate worktree is dirty and cannot be used as immutable release evidence.

No skip or local fixture is counted as checkpoint evidence. CP06 remains BLOCKED pending D-02
through D-08, repository coverage/type-gate repair by their owners, and a clean one-SHA real run.
