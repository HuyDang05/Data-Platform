# L1-M02 business-logic gates

Evidence label: **BUSINESS_LOGIC_ONLY**  
Recorded: 2026-10-12 (Asia/Saigon)  
Baseline commit: `2ecbd33097464dbb50b3cf01e2c4346c6dd5ce91` on `main` (evidence includes the working-tree implementation after this baseline).

## Contract baseline

- L1-C03 Adapter Descriptor v1.0: implementation baseline.
- L1-C04 Technical Validation v1.0: implementation baseline.
- L1-C05 Technical Discovery v1.0: M03-owned DRAFT consumer candidate.
- L1-C10 Public Connector SDK v1.0: business-shape implementation baseline.
- Normalized Adapter Error, Provider Cursor, and Compatibility Report: v1.0.
- L1-C02 remains v1.0 and backward-readable when `adapter_pin` is missing/null; every new M01 DRAFT is pinned.

## Verified commands and results

| Gate | Command | Result |
| --- | --- | --- |
| Format | `uv run ruff format --check .` | PASS, 356 files already formatted |
| Lint | `uv run ruff check .` | PASS |
| Strict typing | `uv run mypy` | PASS, 259 source files |
| Architecture | `uv run python scripts/check_architecture.py` | PASS |
| Contracts | `uv run python scripts/verify_contracts.py --json` | PASS, 21 schema/runtime entries |
| M01 + M02 focused regression | focused connector/source-registry contract, unit, architecture and journey suite | PASS, 70 tests |
| Repository suite + coverage | `uv run pytest -q --basetemp='.pytest-l1m02-final-20261012' -o cache_dir='.pytest-cache-l1m02-final-20261012'` | PASS, 217 tests; 86.09% coverage (threshold 85%); 2 dependency deprecation warnings |
| CP02 deterministic journey | `uv run pytest tests/layer1/e2e/checkpoints/test_cp02_connector_business_journey.py -m e2e --no-cov -q` | PASS, 1 test; `BUSINESS_LOGIC_ONLY` |

The repository suite used an isolated workspace-local pytest base/cache and removed both temporary
directories after the run. No provider account, network, secret, database, container, migration,
or production bootstrap was used by this evidence.

The verified scope covers strict contract shape, immutable catalog construction, enabled-major
selection, exact key/version/checksum resolution, explicit status behavior, compatibility, cursor
binding, normalized technical facts, six pure provider policies, metadata/payload separation,
reader state, M01 pre-DRAFT pinning, exact-pin publication, and historical null-pin reads.

Operational portions of AC03-AC11 remain pending: real provider statements/commands/requests,
pagination, timeout/cancellation cleanup, retry/backoff execution, SDK exception and sink scans,
credential resolution, and real payload reads. Also deferred are L1-NFR-01, L1-NFR-02,
L1-NFR-03, the runtime portion of L1-NFR-05, L1-NFR-07, L1-NFR-08, L1-NFR-09, L1-NFR-14,
L1-NFR-15, and L1-NFR-16, plus provider integration, environment, security hardening,
performance/load, migrations, global bootstrap, deployment, and production activation.

**No L1-CP02 PASS claim is made. L1-CP02 remains DRAFT.**
