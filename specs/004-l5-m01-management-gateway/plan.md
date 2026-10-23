# Implementation Plan: L5-M01 — Management Gateway

**Branch**: `main` (dirty transition tree) | **Date**: 2026-10-15 | **Spec**: [spec.md](spec.md)

## Summary

Add a browser-safe L5-M01 FastAPI module over typed public facades; replace production M03
synchronous request execution with durable enqueue/worker execution; assemble Layer 1 in the main
bootstrap; run Foundation then Layer 1 migrations and combine readiness. Existing demo and
synchronous workflow remain unmounted transition references.

## Constitution check

- [x] One owning module and no feature-first package
- [x] Versioned contract precedes implementation
- [x] Domain remains framework-free
- [x] Cross-module access uses public contracts only
- [x] Data/migration ownership is explicit
- [x] Secrets, tenant scope, retries and audit are designed
- [x] Verification and evidence gates are defined

## Technical context

**Runtime/dependencies**: Python 3.12, FastAPI, SQLAlchemy, Pydantic, Celery/Redis, PostgreSQL
**Storage/migration namespace**: Foundation `public/f000_0001`; Layer 1
`layer1_integration/l1m03_0001`; L5 owns no business tables
**External systems**: Redis task transport; provider adapter only in worker; deterministic fixture
in tests
**Performance budgets**: page size 50/default, 200/max; bounded attempts 3–5; explicit deadlines
**Compatibility strategy**: new DRAFT gateway v1; existing M01/M02/M03 v1 contracts unchanged;
additive migration/readiness wiring

## Concrete structure

```text
src/data_platform/layer5/management_gateway/
src/data_platform/layer1/composition.py
src/data_platform/bootstrap.py
tests/layer5/{unit,contract,integration,architecture,security}/
tests/layer1/{integration,e2e}/
specs/004-l5-m01-management-gateway/
integration/layer1/evidence/
```

## Design artifacts

- `research.md`: decisions and rejected alternatives
- `data-model.md`: owned state and invariants
- `contracts/`: reviewed machine-readable contracts
- `quickstart.md`: reproducible verification
- `traceability.md`: requirement → code → test → evidence

## Delivery sequence

Contract → Domain → Application/Ports → Infrastructure/Adapters → API/Worker → Tests → Evidence

## Risks and rollback

Activation is additive and gated by dependency/readiness checks. Rollback unmounts the gateway and
Layer 1 worker queues while preserving migrations and immutable state. No downgrade/delete is run.
Catalog runtime status can remain NOT_IMPLEMENTED, causing explicit 503/409 instead of fake data.
Post-design constitution review: PASS; no exception/ADR is required.

## 2026-10-22 source-create contract delta

The gateway source-create body is a discriminated union keyed by `connector_key`. Provider-specific
credential input is write-only, immediately converted to a vault reference and excluded from M01
configuration and responses. Generated frontend types are derived from this OpenAPI contract.
Google Drive contract acceptance is distinct from runtime availability and returns the reviewed
fail-closed problem when execution is not enabled.
