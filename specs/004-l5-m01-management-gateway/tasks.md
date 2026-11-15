# Tasks: L5-M01 — Management Gateway and Operational Layer 1

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`
**Rule**: Contract → Domain → Application/Ports → Infrastructure → Surface → Tests → Evidence.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Define gateway OpenAPI and Problem v1 contracts in `specs/004-l5-m01-management-gateway/contracts/` (GW-FR-002/007/008/009).
- [X] T002 [P] [C] Add strict gateway DTOs in `src/data_platform/layer5/management_gateway/contracts.py` (GW-FR-007–009).
- [X] T003 [P] [T] Add schema/OpenAPI contract tests in `tests/layer5/contract/test_management_gateway_contract.py` (GW-SC-006).
- [X] T004 [E] Register DRAFT ownership/compatibility in `integration/layer1/contract-registry.md` (GW-FR-002).

**Checkpoint**: machine-verifiable contracts precede all consumers.

## Phase 2 — Domain

- [X] T005 [D] Implement action/paging/redaction invariants in `src/data_platform/layer5/management_gateway/domain.py` (GW-FR-006/008/009).
- [X] T006 [P] [T] Prove gateway invariants in `tests/layer5/unit/test_gateway_domain.py` (GW-SC-006/007).

## Phase 3 — Application and ports

- [X] T007 [A] Define typed public module facades and gateway service in `src/data_platform/layer5/management_gateway/application.py` (GW-FR-002/005/007/013).
- [X] T008 [A] Add durable M03 workflow port/use cases in `src/data_platform/layer1/validation_discovery/application/durable_workflow.py` (GW-FR-003–005).
- [X] T009 [P] [T] Add application tests in `tests/layer5/unit/test_gateway_application.py` and `tests/layer1/unit/validation_discovery/test_durable_workflow.py`.

## Phase 4 — Infrastructure and adapters

- [ ] T010 [I] Repair polymorphic run and artefact persistence in `src/data_platform/layer1/validation_discovery/infrastructure/db/` (GW-FR-003–005).
- [X] T011 [I] Implement concrete Celery wake/event/metric runtime in `src/data_platform/layer1/validation_discovery/infrastructure/runtime.py` (GW-FR-004/011).
- [ ] T012 [I] Add typed M01/M02/M03 facades and production-safe unavailable provider in `src/data_platform/layer1/composition.py` (GW-FR-001/006/011/013).
- [X] T013 [I] Correct Layer 1 migration namespace/readiness and ordered runner in `src/data_platform/foundation/infrastructure/db/migrations.py` (GW-FR-010).
- [ ] T014 [P] [T] Add persistence/restart/idempotency/cancel/redelivery tests in `tests/layer1/integration/validation_discovery/` (GW-SC-003/004).
- [ ] T015 [P] [T] Add fresh/baseline/readiness tests in `tests/layer1/integration/test_operational_migrations.py` (GW-SC-005).

## Phase 5 — API and workers

- [ ] T016 [S] Bind M03 routes to durable handlers and safe Problems in `src/data_platform/layer1/validation_discovery/api/` (GW-FR-003/005/008).
- [ ] T017 [S] Register durable run/maintenance/outbox tasks in `src/data_platform/layer1/validation_discovery/workers/` and `src/data_platform/layer1/source_registry/workers/` (GW-FR-004/011).
- [X] T018 [S] Implement L5-M01 routes/composition in `src/data_platform/layer5/management_gateway/` (GW-FR-002/006–009).
- [X] T019 [S] Mount operational composition and process roles in `src/data_platform/bootstrap.py` and `src/data_platform/foundation/api/app.py` (GW-FR-001/010/012/014).
- [X] T020 [P] [T] Add gateway API/error/correlation/redaction tests in `tests/layer5/integration/test_management_gateway_api.py` (GW-SC-001/002/007).
- [ ] T021 [P] [T] Add worker/run persistence tests in `tests/layer1/integration/validation_discovery/test_durable_runtime.py` (GW-SC-003/004).
- [X] T022 [P] [T] Add architecture tests in `tests/layer5/architecture/test_gateway_boundaries.py` (GW-FR-013).

## Phase 6 — Verification and evidence

- [X] T023 [T] Run format, lint, typing, contract, unit, architecture, security and full regression gates.
- [ ] T024 [T] Run deterministic E2E, restart/cancel/retry/idempotency and migration gates without provider/CP03 claims.
- [X] T025 [E] Update `integration/layer1/traceability.md`, `integration/layer1/layer1-operational-gap-report.md` and `integration/layer1/evidence/l5-m01-operational-composition.md` with results/rollback/limitations.

## Dependencies and parallel work

T001–T004 → T005–T006 → T007–T009 → T010–T015 → T016–T022 → T023–T025. `[P]` tasks touch
independent files after their input checkpoint. Migration precedes integration; evidence is last.

## Done when

- [x] Every task has an ID, label, action and exact path.
- [x] No skipped/xfail test is counted as evidence.
- [x] All requirements map to code, tests and evidence.
- [x] DRAFT contracts are not described as published.

## 2026-10-16 Convergence — Wave A browser gateway

- [X] T026 [C] Extend the gateway OpenAPI with typed source list/detail/create, configuration schema, validation/discovery command receipts and run/result endpoints in `specs/004-l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml` and `spec.md`.
- [ ] T027 [A] Add browser-safe M01/M02/M03 facades and server-side action guards in `src/data_platform/layer5/management_gateway/application.py` and `contracts.py`.
- [X] T028 [S] Implement explicit source creation, detail, validate, discover, run polling/cancel/retry routes with `202` and `Location` in `src/data_platform/layer5/management_gateway/api.py`.
- [ ] T029 [T] Cover catalog-only API denial, secret/raw-payload redaction, schema parity, durable receipts and restart polling in `tests/layer5/contract/` and `tests/layer5/integration/`.
- [X] T030 [E] Record gateway Wave A routes, contract drift, failure mapping and rollback in `integration/layer1/evidence/l5-m01-wave-a-management-gateway.md`.

**Wave A dependency**: T026 → T027 → T028 → T029 → T030. L5-M01 orchestrates public contracts only and owns no Layer 1 business state.

## Phase 8: Convergence — Operational review gateway

- [X] T031 [C] Extend the gateway OpenAPI with typed assets, runs, candidates, review/approval/publication, manifests, handoffs and audit operations in `specs/004-l5-m01-management-gateway/contracts/openapi-management-gateway-v1.yaml` per O01–O08.
- [ ] T032 [A] Expose browser-safe M03 public facades and enforce actor/action/version/idempotency gates in `src/data_platform/layer5/management_gateway/application.py` per O02–O08 (gates implemented; production M03 facade composition remains).
- [X] T033 [S] Implement asset/detail, run list/detail/actions, approval actions, publish/history/handoff and audit routes in `src/data_platform/layer5/management_gateway/api.py` per O01–O08.
- [X] T034 [T] Verify safe projections, negative publish gates, replay, optimistic concurrency, restart recovery and Layer 2 stub compatibility in `tests/layer5/` per O06–O09.
- [X] T035 [E] Record gateway routes, receipts, negative gates, compatibility and rollback in `integration/layer1/evidence/l5-m01-review-publication-gateway.md` per AC2–AC10.

**Dependency**: T031 → T032 → T033 → T034 → T035. Gateway owns no candidate, manifest, audit or handoff state.

## Phase 9: Convergence — security and production composition

- [ ] T036 [A] Replace the local stateful reference manager with browser-safe M01/M02/M03 public facades in production composition per H07 (contradicts).
- [ ] T037 [A] Enforce Viewer/Operator/Approver/Administrator action policy and organization isolation on every management route per H03 (partial).
- [ ] T038 [S] Add deployment-profile CSRF/CORS, safe error/log projection and audit completeness controls per H03 (partial).
- [ ] T039 [T] Add gateway authorization, tenant isolation, secret-canary, concurrency and recovery tests per H03/H05/H09 (partial).
- [ ] T040 [E] Record security scan and production-route/no-placeholder evidence before cutover per H07/H08 (missing).

**Dependency**: T036 → T037/T038 → T039 → T040.

## Phase 10: Discriminated source-create contract

- [X] T041 [C] Replace the monomorphic create payload with `MongoDBSourceCreateRequest | GoogleDriveSourceCreateRequest` and an explicit `connector_key` discriminator mapping.
- [X] T042 [A] Route one-time MongoDB and Google Drive credentials through the server-managed vault, revoke on failed registration and never return raw credential material.
- [X] T043 [T] Verify discriminator structure, runtime/schema parity, Drive registration, secret absence and MongoDB backward compatibility.
- [X] T044 [E] Synchronize generated consumers and record that the Drive request contract is accepted while its production runtime is fail-closed.

**Dependency**: T041 → T042 → T043/T044. The gateway does not promote connector maturity.

## Phase 11: Google Drive onboarding and durable actions

- [X] T045 [A] Complete Google Drive source onboarding with one-time credential exchange, rollback/revoke on failed registration and DRAFT/NOT_RUN response semantics.
- [X] T046 [S] Expose explicit validate/discover commands only; source creation and GET/refresh must not start provider work or expose Service Account JSON.
- [X] T047 [T] Prove rollback, redaction, no-auto-run and durable command receipt behavior through gateway tests.
- [X] T048 [E] Record CP-L1-B gateway evidence and development activation limitations.

**Dependency**: T045 → T046 → T047 → T048.

## 2026-10-24 closure reconciliation

The final production composition now supplies durable M01/M02/M03 facades, gateway routes,
organization-scoped projections, backend allowed actions, workers and deterministic
restart/idempotency/security tests. Earlier unchecked T010/T012/T014–T017/T021/T024/T027/T029/T032
and T036–T040 are retained as historical convergence rows; implementation portions are superseded
by the later release phases, while deployment-profile CSRF/CORS, real broker/database recovery and
cutover evidence remain `PENDING_EXTERNAL`. See `l1-final-release-gate-2026-10-24.md`.

## Phase 12: Layer 2 M06–M08 management projections (P6)

- [X] T049 [A] Project M01–M08 implementation/configuration/worker readiness from the composed
  runtime instead of frontend constants in `layer2_runtime.py`, `layer2_capabilities.py` and
  `api.py`.
- [X] T050 [S] Expose the trusted V2 session projection and include owner-persisted publication
  receipts in manifest reads without accepting browser-declared roles or cross-owner SQL.
- [X] T051 [T] Extend management V2 contract/integration coverage for the session route, trusted
  authority and honest unavailable publication commands.
- [ ] T052 [E] Execute a real review-to-publication browser journey with configured M06/M07 model,
  durable M08 data and a trusted environment token; retain refresh/restart evidence.

**Dependency**: T049/T050 → T051 → T052. Automated projection tests do not satisfy the live
browser/persistence gate.

## Phase 13: Layer 2 management projection performance (2026-11-14)

- [X] T053 [A] Project a run from its exact replay lineage with bulk snapshot/step reads instead of scanning unrelated runs in `src/data_platform/layer5/management_gateway/layer2_runtime.py`.
- [X] T054 [S] Add bounded cursor pagination and module/state/asset filters for Layer 2 steps, assets and outputs in `src/data_platform/layer5/management_gateway/api.py`.
- [X] T055 [A] Keep default step pages lightweight by returning output counts/references without resolving embedded artifacts in `src/data_platform/layer5/management_gateway/layer2_runtime.py`.
- [X] T056 [T] Verify lineage, safe lightweight step projection, filters and cursors in `tests/layer5/unit/test_layer2_runtime_projection.py` and gateway integration tests.
- [X] T057 [A] Project end-to-end M01–M05 asset completion and per-module success without counting policy-skipped steps in `src/data_platform/layer5/management_gateway/layer2_runtime.py`.

## Phase 14: MongoDB identity recovery guidance (2026-11-14)

- [X] T058 [C] Extend MongoDB source creation with `id_bson_type=auto|objectId|string|int|long|uuid`, defaulting to `auto`, in the management OpenAPI contract.
- [X] T059 [S] Project a safe Vietnamese recovery message for M02 identity/binding quarantine without exposing provider values.

## Phase 15: Layer 2 operator run controls (2026-11-15)

- [X] T060 [S] Accept an operator-authorized `restart` action for active or terminal Layer 2 attempts in `src/data_platform/layer5/management_gateway/api.py`.
- [X] T061 [A] Map `restart` to a fresh-restart reason, dispatch the new run and report `FROM_SCRATCH` separately from checkpoint-reusing replay in `src/data_platform/layer5/management_gateway/layer2_runtime.py`.
- [X] T062 [T] Verify the management route accepts fresh restart only through the operator control boundary in `tests/layer5/integration/test_layer2_management_api.py`.

## Phase 16: Simplified process controls (2026-11-15)

- [X] T063 [A] Resolve fresh restart against the current leaf of a replay lineage even when an operator opens a historical attempt.
- [X] T064 [S] Add an operator-authorized `DELETE /layer2/runs/{run_id}` boundary that delegates deletion to the M01-owned application command.
- [X] T065 [T] Verify restart and process deletion require operator authority in `tests/layer5/integration/test_layer2_management_api.py`.

## Phase 17: Cross-source Entity Resolution control (2026-11-15)

- [X] T066 [A] Project latest-run M04/M05 readiness and explicit blocking reasons without reading provider payloads.
- [X] T067 [S] Add operator-authorized readiness and idempotent cohort-start endpoints for M05.
- [X] T068 [A] Expose `READY_FOR_ENTITY_RESOLUTION` as a distinct workflow phase instead of mislabeling a healthy manual gate as stalled processing.
