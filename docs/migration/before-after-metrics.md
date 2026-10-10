# Architecture Reset metrics

| Metric | Before reset | After reset target |
| --- | ---: | ---: |
| Repository files (including hidden, excluding `.git`) | 1,013 | Measured in final verification |
| Runtime files | 329 | Foundation/shared plus a documentation-only Layer 1 skeleton |
| Layer 1 runtime files | 195 | 0 business implementation files |
| Layer 2 runtime files | 77 | 0 |
| HTTP route decorators | 58 | 3 foundation diagnostic routes |
| Active business migration revisions | 9 | 0 |
| Foundation migration revisions | 1 | 1 |
| Feature specs | 10 | 0; three identifiers reserved only |
| Test files and fixtures | 397 | Focused foundation/shared/architecture/security baseline |
| Old-feature tests identified | 336 | 0 active |
| Direct runtime dependencies | 19 | Foundation-only dependency set |
| Mypy result | 75 errors / 16 files | 0 errors |
| Old non-E2E test result | 1,029 pass, 16 skip, 1 fail | Clean collection, no skip/xfail shims |

The final column is updated with observed values in `architecture-reset-report.md`; a target
is not acceptance evidence by itself.

