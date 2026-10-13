# L1-M03 domain and application gates

Status: **NOT PASS — coverage gates failed**

- Observed: 2026-10-12 (Asia/Saigon)
- Base commit: `2ecbd33097464dbb50b3cf01e2c4346c6dd5ce91`
- Workspace: dirty implementation worktree; this is not immutable release evidence
- Environment: Windows, Python 3.12.11, repository `.venv`

## Results

| Gate | Result |
| --- | --- |
| `python -m ruff check .` | PASS |
| `python -m mypy src` | PASS, 272 source files |
| `python scripts/check_architecture.py --json` | PASS, zero violations |
| Targeted M03 contracts/unit/architecture/integration/security/performance with `--no-cov` | PASS, 45 tests, 3 warnings |
| M03 unit coverage with isolated pytest options | FAIL, 74.17% versus required 90% |
| Repository non-integration/non-e2e suite | 233 tests passed, 29 deselected; FAIL, 81.23% versus required 85% |

The targeted tests establish executable behavior for the implemented module-local paths, but they
do not satisfy T135. The largest uncovered areas are database repositories, API dependencies,
workers, gateways, the dispatcher, and several application error branches. The pytest cache also
reported a non-fatal access warning for `.tmp/pytest-cache`.

Global Layer 1 composition remains disabled.
