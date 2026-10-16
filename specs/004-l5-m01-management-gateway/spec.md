# Module Specification: L5-M01 — Management Gateway

**Status**: DRAFT — operational composition implementation baseline
**Owner**: Layer 5 / L5-M01
**Boundary**: Browser-safe management API and assembly-facing public ports
**Date**: 2026-10-15

## Purpose and outcomes

L5-M01 is the only API used by a browser management client. It aggregates public contracts from
L1-M01, L1-M02 and L1-M03 without owning their business state, contacting providers from request
handlers, importing repositories/ORM entities, or returning secrets and raw source payloads. This
increment also makes Layer 1 operational through the main composition root, durable workers,
ordered migrations and readiness checks. It does not claim CP03-v2 completion.

## User scenarios and testing

1. An authorized operator lists the catalog and sources, inspects source/run/manifest state and
   receives only sanitized projections and backend-computed allowed actions.
2. An authorized operator creates a source/config and requests validation/discovery. Commands are
   idempotent; long-running work returns `202` plus `Location`, survives API/worker restart and is
   processed independently of the browser.
3. An operator cancels a queued/running operation or resumes a supported partial discovery. Durable
   state is returned after reload; unsupported transitions return an explicit conflict.
4. A reviewer inspects eligibility evidence and publishes only an eligible candidate.
5. A deployer runs ordered Foundation then Layer 1 migrations and readiness rejects unknown or
   incompatible heads without destructive changes.
6. A browser request for a catalog-only/unavailable connector is denied before provider work.

### Edge cases

- Equal idempotency replay returns the prior result; changed payload with the same key conflicts.
- Missing resources return 404, denial 403, conflicts 409, validation 422 and unavailable
  dependencies 503.
- Worker redelivery, lost acknowledgement and lease expiry create neither duplicate runs nor
  partial terminal transitions.
- Correlation IDs propagate to audit/outbox/task context.
- Pagination cursors are opaque and bound to scope; invalid cursors are rejected.
- No endpoint substitutes fixed UUIDs, empty pages, fake status or fake success.

## Scope

### In scope

- Main composition of M01, M02 public catalog/policy, M03 durable workflow, SQL session factories,
  credential-reference boundary, audit/outbox, observability and Celery tasks.
- Browser-safe contracts for dashboard, connectors, sources/configs, runs/actions, assets/models,
  candidates/approval, manifests/publication and audit.
- Ordered Foundation/Layer 1 migration and combined readiness behavior.
- Deterministic connector fixture only in tests; production has no fabricated provider.
- Local API, worker, migrate and migration-status roles.

### Out of scope

- React frontend, UI redesign or real MongoDB/S3/Google Drive connections.
- Promoting external PostgreSQL to thesis core.
- Deleting the legacy demo or marking CP03-v2 PASS.
- Returning credentials, secret locators, business records, documents or file bodies.

## Public contracts

| Contract | Producer | Consumers | Version | Compatibility |
| --- | --- | --- | --- | --- |
| `ManagementGatewayOpenApiV1` | L5-M01 | L5-M02/generated client | DRAFT 1.0 | additive evolution; breaking change creates a major |
| `ManagementPageV1` | L5-M01 | L5-M02 | DRAFT 1.0 | opaque cursor and stable query vocabulary |
| `ManagementProblemV1` | L5-M01 | browser clients | DRAFT 1.0 | safe additive extensions |
| `ManagementCommandContextV1` | L5-M01 | L1 public command ports | DRAFT 1.0 | idempotency/correlation semantics immutable |

L5-M01 consumes existing versioned M01/M02/M03 contracts. It never redefines their entities or
passes repositories, ORM rows or provider SDK values across boundaries.

## Domain invariants

- Browser traffic enters through L5-M01 only; authorization and action policy are server-side.
- Request handlers enqueue long work and never execute provider I/O.
- Responses/logs contain no credential material or raw source payload.
- Every command has idempotency and correlation; every mutation is auditable.
- Lists have bounded pagination, allowlisted filters and stable sorting.
- Aggregation is read-only; writes call one owner use case or reviewed coordinator contract.
- Connector actions execute only when M02 explicitly allows them.

## Functional requirements

- **GW-FR-001**: Main composition MUST initialize Layer 1 without `DemoManagementService` and only
  report ready when minimum dependencies are available.
- **GW-FR-002**: L5-M01 MUST be the sole browser management API and consume public contracts only.
- **GW-FR-003**: Validation/discovery requests MUST persist QUEUED state and idempotency before
  enqueue, return 202 plus Location, and never call providers in the request path.
- **GW-FR-004**: Workers MUST claim durable runs, enforce bounded attempts/deadlines, persist
  terminal/cancel/resume/checkpoint state and tolerate redelivery/restart.
- **GW-FR-005**: M03 queries/actions MUST use application/persistence behavior for runs,
  candidates, manifests, health, references and receipts; unsupported behavior fails explicitly.
- **GW-FR-006**: Catalog-only and non-AVAILABLE mutations MUST be rejected by backend policy.
- **GW-FR-007**: Contracts MUST cover dashboard, connectors, sources/configs, actions, runs,
  assets/models, candidates/approval, manifests/publication and audit.
- **GW-FR-008**: Errors MUST distinguish 403/404/409/422/503 using normalized Problem Details with
  a safe correlation ID.
- **GW-FR-009**: Responses and logs MUST exclude secrets, credential material and raw payloads.
- **GW-FR-010**: Foundation and Layer 1 migrations MUST run in order, support fresh/current
  baselines, remain additive and reject incompatible heads at readiness.
- **GW-FR-011**: Production task wake-up, publication and metrics MUST be concrete; no no-op lambda
  or unchecked `getattr` forwarding is permitted in the production path.
- **GW-FR-012**: API, worker, migrate and migration-status MUST have explicit local entry points.
- **GW-FR-013**: Architecture tests MUST prohibit cross-module repository/ORM/entity imports and
  cross-module database joins/writes.
- **GW-FR-014**: Demo code remains available but unmounted from production composition.

## Data ownership

L5-M01 owns no Layer 1 business state. M01 owns source/config state, M03 owns run/candidate/
manifest/reference state, M02 owns catalog/adapter definitions and Foundation owns process-level
audit/readiness. Gateway state is limited to transport correlation and owner-module receipts.

## Security and failure model

Trusted authentication becomes canonical access context before module calls. Authorization is
deny-by-default. Secret resolution stays behind credential-reference and worker/provider ports.
Provider, broker and database failure returns sanitized 503 or a durable failed run; raw exception
bodies never escape. Retries are bounded and only normalized transient errors retry.

## Success criteria

- **GW-SC-001**: Main API starts with Layer 1 composition and no demo dependency.
- **GW-SC-002**: Every M03 response is repository-backed or an explicit error; zero fixed-success
  handlers remain.
- **GW-SC-003**: A deterministic run remains queryable with identical identity/state after rebuilding
  API and worker composition over the same database.
- **GW-SC-004**: Equal replay creates exactly one run; cancellation survives restart; redelivery
  produces one terminal outcome.
- **GW-SC-005**: Fresh and current-baseline migration/readiness tests pass without destructive SQL.
- **GW-SC-006**: Contract, unit, architecture, integration, worker, concurrency, recovery and
  redaction gates pass without skipped/xfail evidence.
- **GW-SC-007**: Catalog-only tests prove denial and zero provider calls.
- **GW-SC-008**: CP02 and CP03-v2 remain NOT PASS without their independent evidence.

## Acceptance checkpoints

1. Contract: OpenAPI/examples are machine-verifiable; ownership/compatibility are registered.
2. Runtime: composition, durable workflow, worker and ordered migrations pass tests.
3. Gateway: routes, policy, error mapping, correlation, paging and redaction pass.
4. Evidence: rollback, limitations and exact results are recorded without CP03 claims.

## Assumptions

- PostgreSQL is the internal system of record and Redis/Celery the production task transport.
- Deterministic fixtures prove orchestration only and do not promote connectors to AVAILABLE.
- The synchronous workflow is transition reference and is not mounted by production.

## Clarifications

No blocking clarification remains.
# Wave A browser-gateway delta (2026-10-16)

The gateway contract now includes typed list/create/detail source operations and explicit
validate/discover run receipts with `202`, `Location` and `Retry-After`. It rejects raw credential
keys and accepts only opaque credential references, applies M02 action decisions, redacts browser
projections and exposes restart-recoverable polling in the local operational profile. Canonical
production composition remains locked while Wave A connectors are `BETA` and until M01/M03 durable
facades replace the local profile store.

## Operational review/publication delta (2026-10-16)

The browser API exposes typed assets, runs, candidates, HITL review, decisions, publication,
manifest history, Layer 2 handoff and audit projections. Commands require an authorized actor and
reason; publish additionally requires an idempotency key and expected manifest version. The gateway
must delegate these rules to M03 in production and must never own or bypass M03 state.
