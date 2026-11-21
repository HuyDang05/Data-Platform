# L4-M03 quality-gate progress

Recorded 2026-11-21 against baseline `d6b22672ce6507909dcd849433b5f59c9a441020` in a dirty
worktree.

| Gate | Result |
| --- | --- |
| Targeted M03 pytest without coverage | PASS: 80 passed, 0 skipped, 1 cache warning |
| Targeted M03 mypy | PASS: 20 source files |
| Ruff check | BLOCKED/FAIL: formatting findings; automatic rewrite could not write several files (`WinError 5`) |
| Full repository pytest with coverage | NOT RUN |
| Real PostgreSQL/race/performance lanes | BLOCKED by producer/target dependencies |

CP06 remains **BLOCKED**. This file records observed results and makes no publication claim.
