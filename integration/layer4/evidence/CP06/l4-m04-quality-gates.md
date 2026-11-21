# L4-M04 quality-gate evidence

Recorded 2026-11-22 against observed HEAD
`1a3b373a4575d2c5a7e6e03920606c5efdc87c39` in a dirty worktree.

| Gate | Result |
| --- | --- |
| Targeted M04 pytest without coverage | PASS: 79 passed, 0 skipped, 1 cache warning |
| Targeted M04 Ruff check / format check | PASS |
| Targeted M04 mypy | PASS: 21 source files |
| Repository architecture checker | PASS |
| Contract verifier | PASS: 70 schemas |
| Full repository pytest with coverage | Tests PASS: 1779 passed, 14 skipped; gate FAIL: 79.91% < 85% |
| Full Ruff format check | FAIL: 8 pre-existing/out-of-scope files require formatting; M04 paths PASS |
| Full Ruff lint | FAIL: out-of-scope `scripts/inspect_database_schemas.py`; the M04 composition import finding was corrected |
| Full mypy | FAIL: 9 errors in 5 out-of-scope Layer 2/5/bootstrap files; targeted M04 remains PASS |
| Real pgvector/race/locked-corpus lanes | BLOCKED by producer contracts and target availability |

The full pytest command completed in 397.13 seconds. Its only failing gate was repository-wide
coverage; no test failed. CP06 remains **BLOCKED** and this evidence makes no publication claim.
