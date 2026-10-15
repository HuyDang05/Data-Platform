# L5-M01 Management Gateway and Operational Composition Evidence

**Date**: 2026-10-15  
**Base**: `160b189cc01f64df4634dbcd966bdd316eb1910a` plus preserved uncommitted deltas  
**Claim**: incremental operational composition; **not** L1-CP02 or L1-CP03-v2 PASS

## Delivered

- Canonical `004-l5-m01-management-gateway` SpecKit package and DRAFT v1 OpenAPI/Problem contracts.
- Main bootstrap builds Layer 1 without importing the demo and mounts `/api/management/v1`.
- Catalog/dashboard use real backend catalog data; uncomposed actions return sanitized Problem 503.
- Durable coordinator persists before dispatch and supports replay, leases, deadlines, cancellation,
  resume and terminal redelivery behavior.
- PostgreSQL store uses M03 run/receipt tables. Celery registers validation/discovery tasks and the
  worker consumes `layer1.m03.runs.v1`. With no AVAILABLE provider, work fails durably as
  `CONNECTOR_NOT_AVAILABLE`; it never returns fabricated success.
- Migration runs Foundation then Layer 1; readiness reads both namespace heads. The Layer 1 reader
  now matches `layer1_integration.alembic_version_layer1`.
- Legacy demo remains opt-in and unmounted from main composition.

## Verification

| Gate | Result |
| --- | --- |
| Full regression | PASS — 332 tests, 2 dependency deprecation warnings |
| mypy | PASS — 296 source files |
| Ruff lint | PASS |
| Architecture checker | PASS — zero violations |
| Existing contract verifier | PASS — 35 registered schemas; L5 DRAFT has a dedicated contract test |

## Remaining limitations

- M01 source list is wired through an assembly-owned public projection adapter. Source create/detail,
  config and M03 candidate/asset/approval/manifest/audit aggregation still return explicit 503.
- The module-local synchronous M03 profile still exists as transition reference, but main
  composition does not mount it.
- Maintenance, M01 outbox and provider-success handlers remain pending.
- Real PostgreSQL fresh/upgrade/restart rehearsal was not executed in this environment.
- No connector is AVAILABLE; no real provider, React UI, Layer 2 handoff or two golden paths exist.

## Rollback

Remove gateway/queue mounting in the prior application image while preserving both migration
namespaces and immutable rows. Do not downgrade/delete. Drain/reconcile queued work and outboxes;
keep connectors NOT_IMPLEMENTED/DISABLED.

L1-CP02 remains DRAFT and L1-CP03-v2 remains **NOT PASS**.
