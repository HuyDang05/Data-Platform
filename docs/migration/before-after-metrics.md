# Architecture Reset metrics

| Metric | Before reset | After reset target |
| --- | ---: | ---: |
| Repository files (tracked) | 1,013 before inventory | 230 including the reset report |
| Runtime files | 329 | 54 foundation/shared tracked files plus a documentation-only Layer 1 skeleton |
| Layer 1 runtime files | 195 | 0 business implementation files |
| Layer 2 runtime files | 77 | 0 |
| HTTP route decorators | 58 | 3 foundation diagnostic routes |
| Active business migration revisions | 9 | 0 |
| Foundation migration revisions | 1 | 1 |
| Feature specs | 10 | 0; three identifiers reserved only |
| Test files and fixtures | 397 | 54 tracked files under `tests/`; 121 tests collected |
| Old-feature tests identified | 336 | 0 active |
| Direct runtime dependencies | 19 | Foundation-only lock: 66 total packages including development tooling |
| Mypy result | 75 errors / 16 files | 0 errors across 109 source files |
| Old non-E2E test result | 1,029 pass, 16 skip, 1 fail | 121 pass; 0 skip/xfail; 86.58% coverage |

Full evidence and the deferred local Docker runtime gate are recorded in
`architecture-reset-report.md`.

