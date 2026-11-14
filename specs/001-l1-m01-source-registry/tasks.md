---
description: "Dependency-ordered implementation tasks for L1-M01 Source Registry"
---

# Tasks: L1-M01 — Source Registry & Connection Configuration

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `quickstart.md`,
`traceability.md`, and `contracts/` in this feature directory.
**Rule**: Tasks follow architecture dependencies, never user-story phases.
**Scope guard**: This pass implements business logic and contract-required safety behavior. It does
not add provider I/O, environment topology, performance work, or broad security hardening.
**Contract guard**: T019 and every later implementation task are blocked until the Phase 1 contract
checkpoint is reviewed and passes machine verification. DRAFT contracts MUST NOT be called BASELINE
unless the authorized Wave S2 review explicitly changes their maturity.
**Composition guard**: This task set builds a module-local composition factory for CP01. It does not
mount L1-M01 in `src/data_platform/bootstrap.py`; global activation requires a separate approved
change after CP01.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.

## Phase 1 — Contract checkpoint (Wave S2 / CP00 entry)

- [X] T001 [C] Reconcile `ConnectorReadReferenceV1` lifecycle ownership, M02 reader capability, M01 revoke authority, and contract maturity without making an unreviewed BASELINE claim in `integration/layer1/contract-registry.md`.
- [X] T002 [C] Record the reviewed Disable `202/PENDING`, publish-fact ownership, access-context vocabulary, Problem Details ownership, and stop/go rules for L1-CP00 and L1-CP01 in `integration/layer1/checkpoints.md`.
- [X] T003 [C] Align all management operations, strict `/api/v1` schemas, ETag/idempotency headers, six-type discriminators, archive confirmation, and safe error responses with the reviewed decisions in `specs/001-l1-m01-source-registry/contracts/openapi-management-v1.yaml`.
- [X] T004 [P] [C] Finalize the strict `1.0` source identity, organization, owner, lifecycle, row-version, and publication projection in `specs/001-l1-m01-source-registry/contracts/source-registration-v1.schema.json`.
- [X] T005 [P] [C] Finalize the immutable six-type endpoint/scope union, credential metadata, adapter pin, lifecycle, and unknown-field rules in `specs/001-l1-m01-source-registry/contracts/source-config-version-v1.schema.json`.
- [X] T006 [P] [C] Finalize sanitized event envelopes, aggregate versions, correlation fields, and supported M01 lifecycle event types in `specs/001-l1-m01-source-registry/contracts/source-lifecycle-event-v1.schema.json`.
- [X] T007 [P] [C] Finalize the idempotent M01-owned revoke-request envelope and reason vocabulary in `specs/001-l1-m01-source-registry/contracts/revoke-read-reference-intent-v1.schema.json`.
- [X] T008 [P] [C] Finalize the M03-owned consumed revoke outcome stub, status semantics, and correlation fields in `specs/001-l1-m01-source-registry/contracts/revoke-read-reference-outcome-v1.schema.json`.
- [X] T009 [P] [C] Finalize safe validation, conflict, authorization, ETag, and failed-gate representations in `specs/001-l1-m01-source-registry/contracts/problem-details-v1.schema.json`.
- [X] T010 [P] [C] Add canonical create, detail, list, and replay examples with no secret or business payload in `specs/001-l1-m01-source-registry/contracts/examples/source-registration-v1.examples.json`.
- [X] T011 [P] [C] Add valid and invalid fixtures for all six endpoint/scope variants in `specs/001-l1-m01-source-registry/contracts/examples/source-config-version-v1.examples.json`.
- [X] T012 [P] [C] Add correlated create/publish/disable/archive event and revoke intent/outcome examples in `specs/001-l1-m01-source-registry/contracts/examples/source-lifecycle-v1.examples.json`.
- [X] T013 [P] [C] Add safe examples for every error code in §15, including validation paths, failed gates, and current ETag, in `specs/001-l1-m01-source-registry/contracts/examples/problem-details-v1.examples.json`.
- [X] T014 [C] Implement strict versioned source-registration and config-version public models from the approved candidates in `src/data_platform/layer1/contracts/v1/source_registry.py`.
- [X] T015 [P] [C] Implement strict lifecycle-event and revoke intent/outcome public models from the approved candidates in `src/data_platform/layer1/contracts/v1/source_events.py`.
- [X] T016 [P] [C] Implement the reviewed L1-C09-compatible problem contract and stable M01 error-code vocabulary in `src/data_platform/layer1/contracts/v1/problems.py`.
- [X] T017 [C] Export only reviewed v1 public contracts, with no ORM or internal application types, from `src/data_platform/layer1/contracts/v1/__init__.py`.
- [X] T018 [C] Extend candidate-schema, example, strict-version, runtime-model, OpenAPI-reference, and consumer compatibility verification in `scripts/verify_contracts.py`.

**Contract checkpoint**: T001–T018 are complete; the ownership/error/Disable decisions are reviewed;
all candidate schemas, examples, public models, and consumer fixtures compile; incompatible or still
unowned contracts stop T019+. A review may keep contracts DRAFT, but implementation cannot proceed
while their shapes or owners remain unresolved.

## Phase 2 — Framework-free domain

- [X] T019 [D] Add `uuid6==2025.0.1` as the pinned UUIDv7 generator dependency and regenerate the lock consistently in `pyproject.toml` and `uv.lock`.
- [X] T020 [P] [D] Define source/config lifecycles, six source types, derived kinds, credential types, TLS modes, and allowed-action enums in `src/data_platform/layer1/source_registry/domain/enums.py`.
- [X] T021 [P] [D] Implement UUIDv7-backed IDs, organization/source keys, owner IDs, normalization, display-name rules, and strong source ETags in `src/data_platform/layer1/source_registry/domain/identifiers.py`.
- [X] T022 [P] [D] Implement closed, immutable endpoint value objects for PostgreSQL, MongoDB, S3-compatible, Google Drive, REST OpenAPI, and MCP Server in `src/data_platform/layer1/source_registry/domain/endpoints.py`.
- [X] T023 [P] [D] Implement closed, immutable scope value objects, canonical lists, valid glob/pattern rules, and contradiction detection for all six types in `src/data_platform/layer1/source_registry/domain/scopes.py`.
- [X] T024 [P] [D] Implement credential-reference metadata, compatibility matrix, TLS-profile references, adapter pins, and discovery-policy snapshots in `src/data_platform/layer1/source_registry/domain/configuration.py`.
- [X] T025 [D] Implement the `LogicalSource` aggregate and immutable `SourceConfigVersion` transitions, including one-publication, draft preservation, reactivation, disable, and terminal archive invariants in `src/data_platform/layer1/source_registry/domain/source.py`.
- [X] T026 [P] [D] Define sanitized mutation decisions, audit facts, lifecycle facts, revoke intents, and observed-health projection values in `src/data_platform/layer1/source_registry/domain/events.py`.
- [X] T027 [D] Implement static whole-config validation, type/kind derivation, HTTPS/port/TLS rules, secret-in-config rejection, and publish-gate evaluation in `src/data_platform/layer1/source_registry/domain/policies.py`.
- [X] T028 [P] [D] Define stable domain failures for duplicate keys, archived mutation, invalid transitions, incompatible credentials, publish gates, and version conflicts in `src/data_platform/layer1/source_registry/domain/errors.py`.
- [X] T029 [D] Implement canonical command normalization plus sanitized before/after hashing that never retains credential material or raw request bodies in `src/data_platform/layer1/source_registry/domain/canonicalization.py`.
- [X] T030 [D] Expose the aggregate and approved domain vocabulary without framework imports in `src/data_platform/layer1/source_registry/domain/__init__.py`.

**Domain checkpoint**: domain imports no FastAPI, Pydantic, SQLAlchemy, Alembic, Celery, psycopg, or
provider SDK; all BR01–BR09 and BR11–BR12 invariants can be exercised with plain Python values.

## Phase 3 — Application use cases and ports

- [X] T031 [P] [A] Define authenticated access context, command metadata, idempotency key, request/correlation identity, and authorization inputs in `src/data_platform/layer1/source_registry/application/models.py`.
- [X] T032 [P] [A] Define source command/query repositories and the atomic M01 unit-of-work boundary covering source, config, receipt, audit, outbox, confirmation, and projections in `src/data_platform/layer1/source_registry/application/ports/persistence.py`.
- [X] T033 [P] [A] Define sanitizing owner-directory, credential-metadata, adapter-descriptor, validation/discovery publish-fact, and revoke-outcome ports without provider or foreign-repository access in `src/data_platform/layer1/source_registry/application/ports/facts.py`.
- [X] T034 [P] [A] Define UUIDv7, clock, event publication, and canonical-result serialization ports in `src/data_platform/layer1/source_registry/application/ports/runtime.py`.
- [X] T035 [A] Implement organization/action authorization, non-disclosing foreign-resource denial, owner-change authority, and allowed-action calculation in `src/data_platform/layer1/source_registry/application/authorization.py`.
- [X] T036 [P] [A] Define sanitized source detail/list/history/audit projections, stable cursor semantics, filters, and page-size limits in `src/data_platform/layer1/source_registry/application/projections.py`.
- [X] T037 [A] Implement atomic source registration with normalized permanent key reservation, v1 DRAFT config, external metadata gates, command receipt, audit, outbox, and exact replay in `src/data_platform/layer1/source_registry/application/commands/register_source.py`.
- [X] T038 [P] [A] Implement next-sequence immutable DRAFT creation while preserving the current publication and checking `If-Match` plus external facts in `src/data_platform/layer1/source_registry/application/commands/create_config_version.py`.
- [X] T039 [P] [A] Implement metadata and owner updates with authority checks, current ETag, row-version increment, audit, outbox, and no config-version mutation in `src/data_platform/layer1/source_registry/application/commands/update_source.py`.
- [X] T040 [A] Implement publication with deterministic locks, same-version validation/discovery facts, enabled adapter, business owner, 900-second candidate freshness, atomic supersession, idempotency, audit, and outbox in `src/data_platform/layer1/source_registry/application/commands/publish_config_version.py`.
- [X] T041 [P] [A] Implement authorized disable with a trimmed 10–500 character reason and one M01 transaction for DISABLED state, receipt, audit, lifecycle event, and durable revoke intent returning only PENDING in `src/data_platform/layer1/source_registry/application/commands/disable_source.py`.
- [X] T042 [P] [A] Implement one-time archive confirmation issuance with plaintext returned once and only digest/expiry persisted in `src/data_platform/layer1/source_registry/application/commands/create_archive_confirmation.py`.
- [X] T043 [A] Implement PLATFORM_ADMIN-only archive from DRAFT/DISABLED with digest verification, one-time consumption, terminal history retention, receipt, audit, and revoke intent in `src/data_platform/layer1/source_registry/application/commands/archive_source.py`.
- [X] T044 [P] [A] Implement same-organization source detail and stable `created_at + source_id` list queries with type/lifecycle/health/owner/name filters in `src/data_platform/layer1/source_registry/application/queries/sources.py`.
- [X] T045 [P] [A] Implement sanitized immutable config history and append-only audit queries with no credential locator, raw URI, secret, or business payload in `src/data_platform/layer1/source_registry/application/queries/history.py`.
- [X] T046 [P] [A] Implement idempotency lookup, canonical request hashing, equal replay, changed-payload conflict, 24-hour expiry, and original safe-result restoration in `src/data_platform/layer1/source_registry/application/idempotency.py`.
- [X] T047 [P] [A] Implement idempotent consumption of M03 validation/discovery health facts and revoke outcomes into non-authoritative M01 projections in `src/data_platform/layer1/source_registry/application/commands/project_external_facts.py`.
- [X] T048 [A] Export only application commands, queries, and ports required by adapters and module composition in `src/data_platform/layer1/source_registry/application/__init__.py`, `src/data_platform/layer1/source_registry/application/commands/__init__.py`, `src/data_platform/layer1/source_registry/application/queries/__init__.py`, and `src/data_platform/layer1/source_registry/application/ports/__init__.py`.

**Application checkpoint**: use cases depend only on the domain, shared kernel contracts, and declared
ports. No command performs provider I/O, resolves a secret, imports M02/M03 internals, or calls an
external dependency while an M01 database transaction is open.

## Phase 4 — Infrastructure and adapters

- [X] T049 [I] Define the seven owned `layer1_integration` tables, constraints, indexes, typed JSONB columns, one-PUBLISHED partial uniqueness, and SQLAlchemy metadata in `src/data_platform/layer1/source_registry/infrastructure/db/models.py`.
- [X] T050 [P] [I] Implement explicit domain/row mapping with canonical JSON, UTC timestamps, immutable config reconstruction, and no ORM leakage in `src/data_platform/layer1/source_registry/infrastructure/db/mappers.py`.
- [X] T051 [I] Implement locked source/config command persistence, permanent normalized-key uniqueness, deterministic publish locking, and sequential version allocation in `src/data_platform/layer1/source_registry/infrastructure/db/source_repository.py`.
- [X] T052 [P] [I] Implement organization-scoped detail/list/history/audit reads, health joins, sanitized projections, and stable cursor pagination in `src/data_platform/layer1/source_registry/infrastructure/db/query_repository.py`.
- [X] T053 [P] [I] Implement scoped `(organization_id, command_kind, idempotency_key)` receipt persistence, expiry lookup, and canonical result replay in `src/data_platform/layer1/source_registry/infrastructure/db/command_receipts.py`.
- [X] T054 [P] [I] Implement append-only sanitized audit persistence and reject update/delete operations in `src/data_platform/layer1/source_registry/infrastructure/db/audit_repository.py`.
- [X] T055 [P] [I] Implement transactional outbox append, lease/release, retry state, and `FOR UPDATE SKIP LOCKED` batch claims in `src/data_platform/layer1/source_registry/infrastructure/db/outbox_repository.py`.
- [X] T056 [P] [I] Implement archive-confirmation digest, expiry, source/admin binding, and one-time atomic consumption in `src/data_platform/layer1/source_registry/infrastructure/db/archive_confirmations.py`.
- [X] T057 [P] [I] Implement idempotent M03-owned observed-health and revoke-outcome projection upserts without changing source lifecycle in `src/data_platform/layer1/source_registry/infrastructure/db/external_projections.py`.
- [X] T058 [I] Implement the SQLAlchemy M01 unit of work so aggregate, config, receipt, audit, outbox, and confirmation changes commit or roll back together in `src/data_platform/layer1/source_registry/infrastructure/db/unit_of_work.py`.
- [X] T059 [P] [I] Implement the injectable `uuid6.uuid7` adapter and deterministic test seam in `src/data_platform/layer1/source_registry/infrastructure/uuid7.py`.
- [X] T060 [I] Implement publish-outside-transaction dispatch for leased lifecycle/revoke messages with idempotent acknowledgement and retry release in `src/data_platform/layer1/source_registry/infrastructure/outbox_dispatcher.py`.
- [X] T061 [I] Export only the concrete M01 adapters required by module composition in `src/data_platform/layer1/source_registry/infrastructure/__init__.py` and `src/data_platform/layer1/source_registry/infrastructure/db/__init__.py`.
- [X] T062 [I] Attach M01 metadata and naming conventions to the isolated Layer 1 Alembic environment in `migrations/layer1/env.py`.
- [X] T063 [I] Create `layer1_integration`, all seven M01 tables, constraints, indexes, and a reversible downgrade in `migrations/layer1/versions/l1m01_0001_source_registry.py`.
- [X] T064 [P] [I] Pin the Layer 1 revision branch, version table, script location, and database URL behavior in `alembic-layer1.ini`.
- [X] T065 [I] Extend migration execution/status support for the `l1_m01` head without weakening the foundation head checks in `src/data_platform/foundation/infrastructure/db/migrations.py`.
- [X] T066 [I] Extend migration namespace reporting for `layer1_integration`, `alembic_version_layer1`, and `l1m01_0001` in `src/data_platform/foundation/contracts/health.py`.
- [X] T067 [I] Teach architecture checks to recognize nested `layer1/source_registry/{domain,application,infrastructure,api}` areas and enforce framework/import ownership rules in `scripts/check_architecture.py`.

**Infrastructure checkpoint**: an empty PostgreSQL database can reach both foundation and M01 heads;
all seven tables are M01-owned; there are no cross-module foreign keys; and faults cannot commit a
source without its required receipt/audit/outbox effects.

## Phase 5 — API and worker surfaces

- [X] T068 [P] [S] Implement strict Pydantic request/query/response models for management commands, filters, pages, history, audit, archive confirmation, and disable PENDING response in `src/data_platform/layer1/source_registry/api/schemas.py`.
- [X] T069 [P] [S] Map authenticated tenant, principal, roles, request ID, and correlation ID into application access context without accepting organization broadening from clients in `src/data_platform/layer1/source_registry/api/dependencies.py`.
- [X] T070 [P] [S] Map domain/application failures to reviewed L1-C09 Problem Details with sanitized violations, failed gates, current ETag, and no stack/downstream payload in `src/data_platform/layer1/source_registry/api/errors.py`.
- [X] T071 [P] [S] Implement register, metadata update, detail, list, ETag, Location, and pagination HTTP behavior in `src/data_platform/layer1/source_registry/api/source_routes.py`.
- [X] T072 [P] [S] Implement config-version create/get/list and publish HTTP behavior with strict idempotency and `If-Match` semantics in `src/data_platform/layer1/source_registry/api/config_routes.py`.
- [X] T073 [P] [S] Implement disable, archive-confirmation, archive, and audit-history HTTP behavior with role/state gates in `src/data_platform/layer1/source_registry/api/lifecycle_routes.py`.
- [X] T074 [S] Assemble and export the versioned `/api/v1` M01 router without mounting it in the global foundation app in `src/data_platform/layer1/source_registry/api/router.py` and `src/data_platform/layer1/source_registry/api/__init__.py`.
- [X] T075 [S] Register and export the bounded outbox dispatch worker task without importing provider adapters or M02/M03 internals in `src/data_platform/layer1/source_registry/workers/outbox_task.py` and `src/data_platform/layer1/source_registry/workers/__init__.py`.
- [X] T076 [S] Build a module-local factory that receives reviewed external fact ports, SQL runtime, clock, publisher, and authorization policy for API/worker/CP01 use, then export it from `src/data_platform/layer1/source_registry/composition.py` and `src/data_platform/layer1/source_registry/__init__.py`.

**Surface checkpoint**: the module-local app exposes only reviewed v1 management contracts; Disable
reports `202/PENDING`; schemas forbid unknown fields; and `src/data_platform/bootstrap.py` remains
unchanged until CP01 approval authorizes a separate activation change.

## Phase 6 — Tests and verification

> Local-first execution note (2026-10-13): real-PostgreSQL environment work is temporarily
> deferred. T089-T092 remain required and unchecked; deterministic/local tests are not completion
> evidence for them. Because T097 depends on T089-T092 and the full quality gate, it also remains
> unchecked until that environment-backed work resumes.

- [X] T077 [P] [T] Validate every candidate JSON Schema, canonical example, forbidden extra field, version mismatch, UUID/date-time format, and sensitive-field exclusion in `tests/layer1/contract/source_registry/test_json_schemas.py`.
- [X] T078 [P] [T] Validate the management OpenAPI paths, operations, local references, media types, headers, status codes, and strict request/response shapes in `tests/layer1/contract/source_registry/test_management_openapi.py`.
- [X] T079 [P] [T] Validate runtime public-model parity plus M02/M03/L5 producer/consumer fixtures without internal imports in `tests/layer1/contract/source_registry/test_consumer_compatibility.py`.
- [X] T080 [P] [T] Cover UUIDv7 identity, permanent normalized key rules, display names, source-kind derivation, ETags, and duplicate archived-key behavior in `tests/layer1/unit/source_registry/test_identity.py`.
- [X] T081 [P] [T] Parameterize valid/invalid endpoints, scopes, credential types, secret-bearing inputs, HTTPS/port/TLS rules, unknown/cross-type fields, and patterns for all six source types in `tests/layer1/unit/source_registry/test_configuration.py`.
- [X] T082 [P] [T] Cover source/config transitions, one PUBLISHED version, multiple candidate versions, publication preservation, reactivation, disable, and terminal archive in `tests/layer1/unit/source_registry/test_lifecycle.py`.
- [X] T083 [P] [T] Cover canonical request equivalence, changed-payload distinction, sanitized hashes, audit snapshots, and rejection of sensitive representations in `tests/layer1/unit/source_registry/test_canonicalization.py`.
- [X] T084 [P] [T] Cover register success/failure, external fact gates, atomic effects, duplicate keys, exact replay, and 24-hour idempotency using in-memory ports in `tests/layer1/unit/source_registry/test_register_source.py`.
- [X] T085 [P] [T] Cover DRAFT creation, metadata/owner updates, old publication preservation, stale ETag, and owner authority using in-memory ports in `tests/layer1/unit/source_registry/test_version_and_update.py`.
- [X] T086 [P] [T] Cover every publish gate, same-version facts, candidate age boundary, disabled adapter, failed-gate aggregation, deterministic supersession, and concurrent intent semantics in `tests/layer1/unit/source_registry/test_publish.py`.
- [X] T087 [P] [T] Cover disable reason rules, `202/PENDING` semantics, atomic revoke intent, archive token digest/expiry/reuse, archive authority, and projected REVOKED outcomes in `tests/layer1/unit/source_registry/test_disable_and_archive.py`.
- [X] T088 [P] [T] Cover tenant isolation, no existence leak, owner/name/type/lifecycle/health filters, allowed actions, cursor stability, and page-size bounds in `tests/layer1/unit/source_registry/test_queries_and_authorization.py`.
- [ ] T089 [P] [T] Verify SQL mappings, unique/partial indexes, immutable version rows, append-only audit, stable queries, receipts, outbox leases, confirmations, and health projections against PostgreSQL in `tests/layer1/integration/source_registry/test_persistence.py`.
- [ ] T090 [P] [T] Verify foundation plus `l1m01_0001` upgrade from empty, both version tables/heads, schema ownership, downgrade isolation, and upgrade from the foundation baseline in `tests/layer1/integration/source_registry/test_migrations.py`.
- [ ] T091 [P] [T] Inject failures before receipt/audit/outbox commit and after commit/response loss to prove rollback or exact replay with no duplicate effects in `tests/layer1/integration/source_registry/test_atomicity_and_recovery.py`.
- [ ] T092 [P] [T] Race metadata updates, config-version allocation, publication, receipt creation, and outbox claims to prove one ETag winner and one effective publication in `tests/layer1/integration/source_registry/test_concurrency.py`.
- [X] T093 [P] [T] Exercise every reviewed management route, status, header, safe problem, sanitized projection, and unknown-field rejection through the module-local FastAPI app in `tests/layer1/integration/source_registry/test_management_api.py`.
- [X] T094 [P] [T] Prove access-context organization scoping, action authorization, foreign-source non-disclosure, audit sanitization, and secret absence across API/error/log/outbox fixtures in `tests/layer1/security/source_registry/test_isolation_and_sanitization.py`.
- [X] T095 [P] [T] Verify nested module dependency direction, framework-free domain, public-contract-only cross-module imports, no cross-module foreign keys, and unchanged global bootstrap in `tests/layer1/architecture/test_source_registry_boundaries.py`.
- [X] T096 [T] Execute CP01 create → publish → new DRAFT → preserve publication → disable → correlated revoke intent → fake REVOKED → retained history/audit, including replay and optional archive, in `tests/layer1/e2e/test_cp01_source_registry_lifecycle.py`.

**Test checkpoint**: T077–T096 pass without skips or xfails. CP01 uses deterministic public-port
fakes only, performs no provider call or M02/M03 database access, and does not count a mock-only
self-attestation as evidence.

## Phase 7 — Evidence and traceability

- [ ] T097 [E] Run formatting, lint, strict typing, unit, contract, architecture, integration, security, coverage, contract verification, and migration checks from `specs/001-l1-m01-source-registry/quickstart.md` and record exact commands/results in `integration/layer1/evidence/l1-m01-quality-gates.md`.
- [X] T098 [P] [E] Record reviewed ownership decisions, schema/example validation, strict-version checks, consumer compatibility, and contract diff results in `integration/layer1/evidence/l1-cp00-source-registry.md`.
- [X] T099 [E] Record the CP01 fake inputs, API/application trace, M01 state/effect counts, audit/outbox snapshots, revoke correlation, sanitized outputs, and stop/go result in `integration/layer1/evidence/l1-cp01-source-registry.md`.
- [X] T100 [E] Close every BR01–BR12 and AC01–AC12 link to concrete code, tests, evidence, and any explicit deferred NFR without claiming unrun proof in `specs/001-l1-m01-source-registry/traceability.md`.
- [X] T101 [E] Update the Layer 1 checkpoint status and evidence index, preserving DRAFT/NOT_IMPLEMENTED language for unapproved modules and recording that global activation remains gated, in `integration/layer1/checkpoints.md` and `integration/layer1/evidence/README.md`. 

## Dependencies and parallel work

- **Contract gate**: T001 and T002 settle ownership/semantics. T003–T013 consume those decisions;
  T014–T018 consume the approved schemas. T019+ MUST NOT start until T018 passes and the checkpoint
  reviewer records a go decision.
- **Domain gate**: T025 depends on T020–T024; T027 depends on T022–T024; T029 depends on T021,
  T024, and T026; T030 follows T020–T029.
- **Application gate**: T035–T047 depend on T030 and the relevant T031–T034 ports/models. T037–T043
  also depend on T046 for command replay semantics. T048 follows all application tasks.
- **Infrastructure gate**: T049 follows T030 and T032. T050–T058 consume T049 plus their relevant
  application ports. T060 depends on T055. T062 precedes T063; T065–T066 follow T063's approved
  namespace/head. T067 precedes architecture evidence.
- **Surface gate**: T068–T073 consume T048 and reviewed public contracts. T074 follows T071–T073;
  T075 follows T060; T076 follows T058–T061 and T074–T075.
- **Test gate**: T077–T079 require T018 and T014–T017; T080–T088 require their implementation
  subjects; T089–T092 require T049–T066; T093–T095 require T067–T076. T096 requires T077–T095.
- **Evidence gate**: T097 and T098 require T077–T095. T099 requires T096. T100 requires T097–T099.
  T101 is last and requires T100.
- **Parallel contract work**: after T001–T002, T004–T013 can proceed in parallel by file; T015 and
  T016 can proceed in parallel after their schemas are approved.
- **Parallel domain work**: after T019, T020–T024 and T026/T028 can proceed in parallel; T025, T027,
  T029, and T030 then converge them.
- **Parallel application work**: T031–T034 are parallel; after shared policies/ports exist, the
  command/query files marked `[P]` can proceed independently.
- **Parallel adapter/surface work**: persistence adapters marked `[P]`, then route files marked `[P]`,
  may proceed concurrently when their declared models and ports are stable.
- **Parallel verification**: T077–T095 can be distributed by file once each implementation dependency
  is complete; T096 and all evidence remain sequential gates.

## Requirement coverage

| Requirement | Primary implementation tasks | Primary verification/evidence tasks |
| --- | --- | --- |
| BR01 / AC01 / AC03 | T021, T025, T027, T037, T049–T053 | T080, T084, T089, T093, T099–T100 |
| BR02 | T020, T027, T037 | T080–T081, T093, T100 |
| BR03–BR04 / AC02 | T022–T023, T027, T029, T068 | T077, T081, T083, T093–T094, T100 |
| BR05 / AC07 | T024, T027, T033, T037–T038 | T079, T081, T084–T085, T100 |
| BR06 / AC11 | T021, T025, T035, T039 | T085, T088, T094, T100 |
| BR07 / AC05 | T025, T038, T049–T051 | T082, T085, T089, T096, T100 |
| BR08 | T022–T024, T027, T068 | T077, T081, T093–T094, T100 |
| BR09 / AC08–AC10 | T025, T027, T040–T043, T055–T060, T072–T075 | T086–T087, T091–T093, T096, T099–T100 |
| BR10 / AC12 | T036, T044–T045, T052, T068–T073 | T088–T089, T093–T094, T100 |
| BR11 / AC04 / AC06 | T021, T037–T043, T046, T051–T053 | T084–T087, T091–T093, T096, T100 |
| BR12 | T026, T029, T037–T043, T054–T060, T070 | T083–T087, T091, T094, T096, T099–T100 |
| CP00 | T001–T018 | T077–T079, T098, T100–T101 |
| CP01 | T031–T076 | T080–T097, T099–T101 |

## Extension hooks

- `.specify/extensions.yml` is absent, so there are no enabled mandatory or optional extension hooks
  to execute for this feature.

## Done when

- [ ] T001–T101 are complete in dependency order and every task has an ID, label, action, and exact path.

## 2026-10-16 Convergence — Wave A source management

- [ ] T102 [C] Extend the canonical M01 behavior and browser-facing source/config projections for Wave A credential references, discovery scope, lifecycle state and server-authoritative `allowed_actions` in `specs/001-l1-m01-source-registry/spec.md`, `data-model.md` and `contracts/`.
- [ ] T103 [A] Add M01 source creation/detail/config-history facades that consume the M02 policy port before persistence and never resolve or return credential material in `src/data_platform/layer1/source_registry/application/`.
- [ ] T104 [I] Compose durable SQL-backed source creation and detail/history queries without changing M02/M03 ownership in `src/data_platform/layer1/source_registry/composition.py` and `src/data_platform/layer1/composition.py`.
- [ ] T105 [T] Cover Wave A source registration, catalog-only denial, credential-reference sanitization, lifecycle projections and restart persistence in `tests/layer1/unit/source_registry/` and `tests/layer1/integration/source_registry/`.
- [ ] T106 [E] Record M01 Wave A contract/task/test evidence and rollback in `specs/001-l1-m01-source-registry/traceability.md` and `integration/layer1/evidence/l1-m01-wave-a-source-management.md`.

**Wave A dependency**: T102 → T103 → T104 → T105 → T106. M01 stores only opaque credential references and owns no provider calls or run state.
- [ ] Contract ownership and compatibility are reviewed before implementation; DRAFT is never reported as BASELINE without approval.
- [ ] Domain remains framework-free and all cross-module interaction uses reviewed public ports/contracts.
- [ ] All BR01–BR12 and AC01–AC12 map to implementation, non-skipped tests, and retained evidence.
- [ ] Empty-database migration, atomicity, concurrency, authorization, sanitization, CP00, and CP01 evidence pass.
- [ ] No provider I/O, secret resolution, M02/M03 internal import/database access, Layer 2 management role, or premature global bootstrap activation is introduced.

## Phase 12: Convergence — hardening and cutover readiness

- [ ] T107 [A] Complete Viewer/Operator/Approver/Administrator authorization and organization isolation for source/config commands and queries in `src/data_platform/layer1/source_registry/application/` per H03 (partial).
- [ ] T108 [T] Prove concurrent commands, database reconnect, fresh/upgrade migration failure handling and tenant non-disclosure in `tests/layer1/integration/source_registry/` per H03/H05/H09 (missing).
- [ ] T109 [E] Record M01 security/migration/cutover evidence without activating Layer 1 in `integration/layer1/evidence/l1-m01-hardening.md` per H07–H09 (missing).

## 2026-10-24 closure reconciliation

T102–T106 are functionally superseded by the production source/vault/runtime work referenced by
L5-M02 T055–T059 and the final release evidence; their old unchecked boxes are retained as history,
not as a claim that the code is absent. T089–T092 and T107–T109 remain `PENDING_EXTERNAL` where they
require real PostgreSQL concurrency/reconnect/cutover proof. Automated M01 regressions pass in the
461-test gate; no live checkpoint is promoted.

**Dependency**: T102–T106 → T107 → T108 → T109.

## Phase 13: Multi-connector configuration contract

- [X] T110 [C] Lock the Google Drive source configuration contract to a service-account credential reference, optional shared drive endpoint, bounded roots, recursion, MIME filters, shortcut policy and maximum depth in the M01 JSON Schema and runtime models.
- [X] T111 [A] Accept Google Drive through the existing M01 registration boundary while persisting only an opaque `SERVICE_ACCOUNT` credential reference and retaining MongoDB compatibility.
- [X] T112 [T] Prove Drive configuration validation, encrypted service-account storage and raw-secret exclusion in M01 unit and gateway registration tests.
- [X] T113 [E] Link this delta to the multi-connector evidence without claiming Google Drive production availability.

**Dependency**: T110 → T111 → T112 → T113. No migration is required because endpoint, scope and adapter snapshots are versioned JSON payloads.

## Phase 14: Google Drive credential hardening

- [X] T114 [D] Restrict Service Account JSON to the reviewed field whitelist, safe receipt metadata, tenant isolation and encrypted-at-rest storage in `source_registry/infrastructure/credentials.py`.
- [X] T115 [T] Prove parse limits, unknown-field rejection, redaction, restart resolution, revoke and organization isolation in `tests/layer1/unit/source_registry/`.
- [X] T116 [E] Record CP-L1-B credential evidence and rollback without retaining private-key material.

## Phase 15: MongoDB identity binding repair (2026-11-14)

- [X] T117 [C] Add `auto` as the safe MongoDB `_id` binding default while preserving explicit supported BSON types in `src/data_platform/layer1/contracts/v1/source_registry.py` and the M01 domain scope.
- [X] T118 [S] Carry the MongoDB `_id` selection through management source creation and configuration parsing without rewriting existing source data in `src/data_platform/layer1/composition.py`.
- [X] T119 [T] Verify default/explicit MongoDB scope compatibility and persistence with focused source-registry and gateway tests.

**Dependency**: T114 → T115 → T116.
