# L4-CP01 Fake-Boundary Evidence

- Observed: 2026-11-23 (Asia/Saigon)
- Source baseline: `f96ab16e7851911beb2ba2af5c75563657532d0d`
- Worktree classification: dirty implementation candidate; no immutable release SHA claimed
- Result: **LOCAL_CANDIDATE_PASS; REAL INTEGRATION BLOCKED**
- Contract decision owner: Huy (OQ-01 through OQ-05 approved on 2026-11-23)

## Environment and dependency versions

- Python 3.12.11
- pytest 9.1.1
- Ruff 0.16.6
- mypy 2.3.1
- M01 public V1 contracts: `ACCEPTED_LOCAL` at CP00
- Identity, M08, M02-M07, audit and quota boundaries: fakes or local adapters only for CP01
- Real L3-M01/L3-M04 producer/consumer and release-eligible snapshot evidence: unavailable

## Reproducible commands and observed output

```powershell
.venv\Scripts\python.exe scripts/verify_contracts.py --json
.venv\Scripts\python.exe scripts/check_architecture.py
.venv\Scripts\ruff.exe check src tests
.venv\Scripts\mypy.exe --strict src/data_platform/layer4/unified_access tests/layer4/unified_access_support.py tests/layer4/contract/unified_access tests/layer4/unit/unified_access tests/layer4/security/unified_access tests/layer4/integration/unified_access tests/layer4/e2e/unified_access tests/layer4/performance/unified_access
.venv\Scripts\python.exe -m pytest --no-cov --basetemp=$env:TEMP\pytest-m01-final -o cache_dir=$env:TEMP\pytest-cache-m01-final tests/layer4/contract/unified_access tests/layer4/unit/unified_access tests/layer4/architecture/unified_access tests/layer4/security/unified_access tests/layer4/integration/unified_access tests/layer4/e2e/unified_access tests/layer4/performance/unified_access -q
```

Observed:

- contract verifier: `status=passed`, `schema_count=75`;
- architecture: `passed`, zero M01 violations;
- Ruff lint: `All checks passed`;
- M01-scoped strict mypy: `Success: no issues found`;
- M01 focused acceptance suite: `66 passed, 1 warning in 3.85s`;
- registry regression checks after preserving the pre-existing registry: `2 passed`.

The full repository suite completed with `2055 passed, 14 skipped` before the registry preservation
fix, with two registry assertions failing. Both failed assertions passed after the fix. The global
gate remains red because repository coverage is 80.48% versus 85%, global mypy reports nine
pre-existing/non-M01 errors, and the global format check reports unrelated legacy files. Therefore
T094 and CP06 remain open.

## Acceptance mapping

| Concern | Evidence |
|---|---|
| anonymous/forged/PRE deny and no discovery | `test_identity_policy_isolation.py`, `test_cp01_fake_boundary.py` |
| PRE/head/plan/retrieval/compose/POST/revalidate/audit order | `test_execute_query_ordering.py`, `test_cp01_fake_boundary.py` |
| bounded ingress and deadline | `test_ingress_validation.py`, `test_deadline_cancellation.py` |
| exact multi-scope pins | `test_snapshot_propagation.py` |
| head/policy race withholding | `test_release_revalidation.py` |
| required/optional honest outcomes | `test_branch_outcomes.py` |
| nested masking, safe audit and error concealment | security suites under `tests/layer4/security/unified_access/` |
| cursor tamper and cross-context reuse | `test_cursor_binding.py` |
| deterministic replay | `test_deterministic_replay.py` |
| truthful capability | `test_cp01_fake_boundary.py`, `test_rest_surface.py` |

All allowed content in CP01 is synthetic fixture content. It is not accepted business content.

## Known unavailable capabilities and rollback

`CURATED`, `VECTOR`, `GRAPH`, `LINEAGE`, and `POLICY` remain `UNAVAILABLE` without accepted real
dependency/checkpoint evidence. Runtime query ingress is disabled by default. Rollback is to keep
`enable_layer4_unified_access_runtime=false` and restart; Layer 3 has no M01-owned writes or schema
to undo. Re-enabling requires explicit dependency wiring and renewed readiness checks.
