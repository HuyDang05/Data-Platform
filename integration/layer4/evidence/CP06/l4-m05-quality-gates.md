# L4-M05 quality gates

Recorded 2026-11-22 against baseline `10a3e656df5bfec0510323ef6022e33efe5aaec6` with a dirty
worktree. CP06 remains BLOCKED.

## M05-scoped gates

| Command/lane | Result |
| --- | --- |
| Ruff over M05 source/tests | PASS |
| mypy over M05 source/tests | PASS, 45 files |
| contract/unit/security/architecture/local integration/performance pytest | PASS, 50 tests |
| branch-aware M05 coverage | PASS, 86.05% against 85% threshold |

## Repository-wide gates

| Gate | Result |
| --- | --- |
| `python -m ruff check .` | FAIL: one pre-existing import-order violation in `scripts/inspect_database_schemas.py` |
| `python -m mypy` | FAIL: 9 errors in 5 out-of-scope files under L2, L5 and `bootstrap.py` |
| `python -m pytest -q` | Tests PASS: 1851 passed, 14 skipped, 2 warnings; gate FAIL because total coverage is 79.94%, below 85% |

The full pytest invocation did not use `--no-cov`. Warnings were an upstream Starlette deprecation
and inability to write `.tmp/pytest-cache`; neither changed test outcomes. No M05 real-target test was
created or skipped: T045-T049 remain absent until their producer and infrastructure prerequisites
exist.

CP06 cannot pass from this dirty baseline. Corrective work is to resolve the repository-wide Ruff,
mypy and coverage debt outside M05, provide real graph prerequisites, then rerun all gates from one
clean immutable SHA.
