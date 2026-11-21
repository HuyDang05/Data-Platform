# L4-M02 CP06 quality gates

Recorded 2026-11-21 against base HEAD `d6b22672ce6507909dcd849433b5f59c9a441020`. The implementation
worktree is uncommitted, so a one-SHA release claim is not possible.

| Gate | Result |
| --- | --- |
| Ruff format check (M02 scope) | PASS, 58 files already formatted |
| Ruff lint (M02 scope) | PASS |
| mypy (M02 scope) | PASS, 22 source files |
| `scripts/check_architecture.py` | PASS |
| `scripts/verify_contracts.py --json` | PASS, 70 schemas |
| M02 unit/contract/security/architecture/integration-readiness/performance | PASS, 62 tests |
| Full `pytest -q --no-cov` | BLOCKED: 1460 passed, 14 skipped, 140 setup errors |
| Full Ruff format | BLOCKED: 8 pre-existing files would be reformatted |
| Full Ruff lint | BLOCKED: 1 pre-existing import-order error in `scripts/inspect_database_schemas.py` |
| Full mypy | BLOCKED: 9 pre-existing errors across 5 non-M02 files |

All full-suite errors share the pre-existing Windows temp cleanup condition: pytest cannot remove
`D:\PROJECT\Data Platform\.tmp\pytest` (`PermissionError [WinError 5]`). They are outside M02 test
paths, but the full gate is not waived. Required real CP02/03/04 targets are also unavailable.
The full-repository Ruff/mypy failures are outside the new M02 paths; scoped M02 gates remain green.

Overall status: **CP06 BLOCKED**. Corrective actions: release the locked temp directory, rerun full
pytest on an immutable committed candidate, then run accepted real producer/consumer lanes.
