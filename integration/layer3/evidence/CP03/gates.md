# CP03 gate results

Run on 2026-11-20 from an uncommitted workspace based on
`4ffec4c404de9233f8d88182b7d67c831ba16174`.

| Gate | Result |
| --- | --- |
| L3 Ruff format/check | PASS (71 files formatted; checks pass after fixes) |
| L3 mypy | PASS, 42 source files |
| L3 tests | PASS, 52 tests, no skip/xfail |
| Contract registry | PASS, 66 schemas |
| Architecture checker | PASS, zero violations |
| Full pytest functional rerun (`--no-cov`) | PASS: 1,295 passed, 6 pre-existing capability skips not counted as CP03 evidence |
| Full pytest with branch coverage | BLOCKED: initial 1,291 passed plus 4 then-fixed regressions; coverage 78.70% < 85% |
| Fixed regression subset | PASS, 32 tests |
| Full Ruff format/lint | BLOCKED by 6 unscoped format files and 1 unrelated import-order error |
| Full mypy | BLOCKED by 7 pre-existing errors outside L3 after the L3 bootstrap unpack fix |
| PostgreSQL migration/roles | NOT RUN; no isolated database supplied |

The four initial functional failures were expectations for the new health field, ninth worker and L3
migration head; all were updated, the affected 32-test subset passed, and the complete functional
rerun passed 1,295 tests in 125.74 seconds. This does not conceal the independently failing 85%
coverage gate or count six capability skips as evidence.
