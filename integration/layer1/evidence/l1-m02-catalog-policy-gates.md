# L1-M02 Connector Catalog and Capability Policy Evidence

**Date**: 2026-10-15
**Scope**: CAT-FR-001–012 / CAT-SC-001–005, business logic and machine contracts only
**Repository base**: `160b189cc01f64df4634dbcd966bdd316eb1910a` plus current uncommitted delta
**Checkpoint claim**: no CP02 or CP03 PASS claim

## Delivered evidence

- Canonical backend catalog contains exactly 15 unique connector keys.
- Partition is exactly six `THESIS_CORE` and nine `CATALOG_ONLY`.
- Catalog definitions and executable adapter bindings are separate structures.
- Server policy denies create/validate/discover/publish for every catalog-only connector and denies
  core connectors without AVAILABLE status/evidence.
- M01 register/create-config/publish commands consume the public policy decision before continuing.
- M03 data kinds are restricted to NOSQL/UNSTRUCTURED_FILE and non-eligible assets cannot publish.
- Legacy six-type values remain readable through an explicit mapping; `MCP_SERVER` creates no
  sixteenth catalog card.
- Operational PostgreSQL regression tests remain green; external PostgreSQL is catalog-only.

## Contract versions and maturity

| Contract | Version | Maturity |
| --- | --- | --- |
| ConnectorDefinition / ConnectorCatalog | 1.0 | DRAFT / BUSINESS_LOGIC_ONLY |
| ConnectorCapabilityDecision | 1.0 | DRAFT / BUSINESS_LOGIC_ONLY |
| AssetEligibilityDecision | 1.0 | DRAFT / BUSINESS_LOGIC_ONLY |
| Adapter/source/config legacy contracts | existing 1.0 | meaning unchanged; historical readability retained |

## Verification results

| Command | Result |
| --- | --- |
| `uv run pytest` focused catalog/policy/eligibility | PASS — 13 tests |
| `uv run pytest` Layer 1 unit/contract regression | PASS — 85 tests |
| `uv run pytest tests/layer1 --no-cov` | PASS — 178 tests |
| `uv run pytest --no-cov` | PASS — 324 tests, 2 dependency deprecation warnings |
| `uv run python scripts/verify_contracts.py --json` | PASS — 35 schemas |
| `uv run mypy src/data_platform/layer1` | PASS — 227 source files |
| `uv run ruff check .` | PASS |
| `uv run ruff format --check` on changed Python files | PASS after formatting |
| `uv run ruff format --check .` | PRE-EXISTING REPOSITORY FAILURE — three unrelated test files would be reformatted |
| `git diff --check` | PASS after removing two documentation trailing-space findings; LF/CRLF warnings only |

The three unrelated whole-repository format findings are
`tests/demo/test_management_console_api.py`, `tests/unit/foundation/test_process_shells.py` and
`tests/unit/foundation/test_settings.py`. They were not modified because they are outside this work
package; Ruff lint and every test still pass.

## Runtime availability

No connector is `AVAILABLE`. Every definition is initially `NOT_IMPLEMENTED`, because this package
adds no provider network adapter and produces no provider conformance evidence. Existing PostgreSQL
adapter code remains a reference/regression fixture and does not enable the external PostgreSQL card.

## Deferred

- React/L5 UI and generated browser client.
- New provider adapters, credentials/OAuth and network conformance.
- Global M03 worker/runtime activation.
- Migration from legacy v1 storage to source/config v2.
- CP03-v2 NoSQL and file golden paths, restart/recovery and Layer 2 handoff.
