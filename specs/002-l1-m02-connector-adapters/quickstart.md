# Quickstart Validation — L1-M02 Business Logic

This guide applies after the business-logic tasks are implemented. It validates deterministic contracts and logic only. It does not validate provider connectivity, environment setup, security hardening, performance, production composition, or L1-CP02 completion.

## Prerequisites

- Python 3.12.11 and uv 0.12.7 from the repository baseline.
- Reviewed L1-M02 contract candidates.
- Deterministic descriptor catalog, M01 in-memory unit of work, and provider-fact fakes.
- No provider account, secret, database, container, cloud service, or network access.

## Static and contract gate

```powershell
uv sync --frozen
uv run ruff format --check .
uv run ruff check .
uv run mypy
uv run python scripts/check_architecture.py
uv run python scripts/verify_contracts.py
uv run pytest tests/layer1/contract/connector_adapters tests/layer1/architecture/test_connector_adapter_boundaries.py
```

Expected: schemas/examples validate; unknown fields/enums fail; no provider SDK appears in domain/application/contracts; M01 consumes only its port; discovery and reader payload models remain separate.

## Domain and application gate

```powershell
uv run pytest tests/layer1/unit/connector_adapters tests/layer1/unit/source_registry
```

Expected coverage:

1. Six descriptor families register without conflict.
2. Duplicate key/version with another checksum is rejected.
3. Pre-DRAFT selection returns exactly one ENABLED descriptor for source type/major.
4. Zero or ambiguous selection creates no DRAFT.
5. Exact lookup rejects wrong key/version/checksum/source type and never selects `latest`.
6. DEPRECATED and DISABLED business behavior is explicit.
7. Compatibility reports are deterministic and side-effect free.
8. Provider policies permit only the technical operations declared in BR07–BR12.
9. Cursor binding/corruption fails without silent restart.
10. Reader reference/config/pin/scope/capability mismatch fails before a handle is opened.

## M01 pinning compatibility gate

```powershell
uv run pytest tests/layer1/contract/source_registry/test_consumer_compatibility.py
uv run pytest tests/layer1/unit/source_registry/test_register_source.py tests/layer1/unit/source_registry/test_version_and_update.py
```

Expected:

- historical L1-C02 v1 fixtures with null/missing `adapter_pin` remain readable;
- every new register/create-config result contains the selected exact pin;
- pin selection occurs before DRAFT construction;
- the pin is committed or rolled back with the DRAFT/audit/outbox/receipt in the existing unit of work;
- idempotent replay returns the originally pinned result.

## Deterministic business journey

```powershell
uv run pytest tests/layer1/e2e/checkpoints/test_cp02_connector_business_journey.py -m e2e --no-cov
```

Journey:

1. M01 receives a PostgreSQL create request without a pin.
2. Its consumer port selects the single reviewed major-1 ENABLED descriptor.
3. M01 persists a DRAFT carrying the exact key/version/checksum.
4. M02 resolves that exact binding; wrong checksum fails without returning a factory.
5. Fake technical facts normalize to C04 and the M03-owned C05 candidate.
6. Only metadata appears; the reader payload surface is unreachable from the discovery flow.
7. Business close completes and no M01/M03 state is changed by M02.

Expected evidence label: `BUSINESS_LOGIC_ONLY`. The test must not update `integration/layer1/checkpoints.md` to PASS.

## Explicitly deferred gates

Do not run or claim provider integration, TLS/secret/egress scans, retry timing, leak/resource tests, latency/load benchmarks, migrations, container/cloud setup, global bootstrap, or production readiness under this quickstart. Those require a later plan and are still mandatory before CP02 or production activation.

## Catalog and server-policy validation

```powershell
uv run pytest tests/layer1/unit/connector_adapters/test_connector_catalog.py --no-cov
uv run pytest tests/layer1/contract/connector_adapters/test_connector_catalog_contract.py --no-cov
uv run pytest tests/layer1/unit/source_registry/test_connector_policy_guard.py --no-cov
uv run pytest tests/layer1/unit/validation_discovery/test_asset_eligibility.py --no-cov
uv run pytest tests/layer1/architecture --no-cov
```

Expected results:

- exactly 15 unique definitions, split 6 THESIS_CORE / 9 CATALOG_ONLY;
- zero AVAILABLE definitions because this package produces no provider conformance evidence;
- catalog-only and unavailable actions are rejected with stable safe codes before adapter/provider I/O;
- legacy v1 source types remain readable but do not authorize new actions;
- non-eligible assets cannot publish;
- operational PostgreSQL foundation behavior is not modified;
- CP02 and CP03 remain NOT PASS.
