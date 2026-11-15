---
description: "Dependency-ordered implementation tasks for L2-M01 Processing Workflow Orchestrator"
---

# Tasks: L2-M01 — Processing Workflow Orchestrator

**Input**: `spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`,
`traceability.md`, and `.specify/memory/constitution.md`.
**Owner**: Layer 2 / L2-M01 (`data_platform.layer2.processing_workflow`).
**Rule**: Execute by architecture dependency, not by user story. M01 never reads provider content,
queries Layer 1 tables, imports Layer 1 internals, or implements M02–M08 business algorithms.

## Format

`- [ ] T001 [P?] [C|D|A|I|S|T|E] Action with exact file path`

Labels: Contract, Domain, Application/Ports, Infrastructure/Adapters, Surface, Tests, Evidence.
`[P]` means the task may run in parallel only after its listed prerequisites are complete.

## Phase 1 — Contract checkpoint

- [X] T001 [C] Implement strict v1 correlation, checkpoint, artifact, evidence, workflow-context and digest value models without generic business payload maps in `src/data_platform/layer2/processing_workflow/public/v1/common.py` [L2-M01-BR13, L2-M01-NFR02, L2-M01-NFR09]
- [X] T002 [P] [C] Implement `ManifestIntakeReceiptV1` with accepted/duplicate/quarantined invariants and safe reason codes in `src/data_platform/layer2/processing_workflow/public/v1/intake.py` [L2-M01-BR02, L2-M01-BR08]
- [X] T003 [P] [C] Implement strict `ProcessingStepCommandV1` and `ProcessingStepStatusV1`, referencing canonical Layer 1 v1 handoff contracts rather than redefining them, in `src/data_platform/layer2/processing_workflow/public/v1/steps.py` [L2-M01-BR01, L2-M01-BR13, L2-M01-BR15, L2-M01-BR16, L2-M01-BR17, L2-M01-BR22]
- [X] T004 [P] [C] Implement idempotent `WorkflowControlCommandV1` and stable action/outcome enumerations in `src/data_platform/layer2/processing_workflow/public/v1/controls.py` [L2-M01-BR18, L2-M01-BR19, L2-M01-BR20, L2-M01-BR23]
- [X] T005 [P] [C] Implement read-only `ProcessingRunStatusV1` and bounded step-count projection contract in `src/data_platform/layer2/processing_workflow/public/v1/projections.py` [L2-M01-NFR01, L2-M01-NFR06]
- [X] T006 [C] Register supported M01 contract majors/minors, message types, operations, states and stable reason codes in `src/data_platform/layer2/processing_workflow/public/v1/registry.py` [L2-M01-BR02, L2-M01-BR06, L2-M01-NFR09]
- [X] T007 [C] Export only the reviewed M01 v1 public surface and keep all contracts DRAFT until evidence supports promotion in `src/data_platform/layer2/processing_workflow/public/v1/__init__.py` [L2-M01-NFR09]
- [X] T008 [C] Re-export the versioned surface without exposing domain, ORM or adapter types in `src/data_platform/layer2/processing_workflow/public/__init__.py` [L2-M01-AC11]
- [X] T009 [C] Extend schema generation/drift validation for all five M01 runtime models, reviewed schemas and examples in `scripts/verify_contracts.py` [L2-M01-NFR09]
- [X] T010 [P] [T] Add JSON Schema/Pydantic parity, unknown-field/major and prohibited-content contract tests in `tests/layer2/contract/processing_workflow/test_public_contracts.py` [L2-M01-AC08, L2-M01-AC12]
- [X] T011 [P] [T] Add canonical L1 producer-fixture consumption and dynamically constructed M02/M03 handoff-command tests in `tests/layer2/contract/processing_workflow/test_l1_manifest_compatibility.py` [L2-M01-BR01, L2-M01-BR03, L2-M01-BR04, L2-M01-AC11]
- [X] T012 [T] Add runtime-schema versus reviewed-schema drift assertions, including correlation/causation and additive-minor policy, in `tests/layer2/contract/processing_workflow/test_contract_drift.py` [L2-M01-NFR09]
- [X] T013 [C] Register M01 DRAFT producer/consumer directions and compatibility rules without promoting checkpoint maturity in `integration/layer2/contract-registry.md` [L2-M01-NFR09]

**Contract checkpoint**: T001–T013 are reviewed and machine-verifiable; the canonical L1 fixture is
the only source handoff representation; prohibited payloads/secrets are rejected; DRAFT maturity
is unchanged. This checkpoint blocks T014 and all later implementation tasks.

## Phase 2 — Framework-free domain

- [X] T014 [D] Implement typed run/step/snapshot/semantic/effect identities and canonical SHA-256 key algorithms in `src/data_platform/layer2/processing_workflow/domain/identifiers.py` [L2-M01-BR07, L2-M01-BR16]
- [X] T015 [P] [D] Implement fail-closed canonical event, version, binding, reference and asset eligibility validation in `src/data_platform/layer2/processing_workflow/domain/intake.py` [L2-M01-BR01–L2-M01-BR06, L2-M01-BR22]
- [X] T016 [P] [D] Implement versioned orchestration policy values, retry/deadline/budget bounds and supported route declarations in `src/data_platform/layer2/processing_workflow/domain/policy.py` [L2-M01-BR06, L2-M01-BR09–L2-M01-BR12, L2-M01-BR21]
- [X] T017 [D] Implement deterministic MongoDB/Drive DAG materialization, conditional M05/M06/M07 rules, M08 gate edges, canonical sealing and immutable snapshot checksum in `src/data_platform/layer2/processing_workflow/domain/snapshots.py` [L2-M01-BR09–L2-M01-BR13]
- [X] T018 [P] [D] Implement `ProcessingRun` state transitions, revisions, pause/resume/cancel guards, terminal outcomes and replay lineage in `src/data_platform/layer2/processing_workflow/domain/runs.py` [L2-M01-BR14, L2-M01-BR18–L2-M01-BR21]
- [X] T019 [P] [D] Implement `StepRun` transitions, dependency activation, bounded attempts, leases, monotonic fencing and stale-status no-op semantics in `src/data_platform/layer2/processing_workflow/domain/steps.py` [L2-M01-BR11–L2-M01-BR17, L2-M01-BR21–L2-M01-BR22]
- [X] T020 [D] Implement safe immutable orchestration decisions with actor/module, reason, snapshot, correlation and causation metadata in `src/data_platform/layer2/processing_workflow/domain/decisions.py` [L2-M01-NFR02, L2-M01-NFR06]
- [X] T021 [P] [D] Define stable domain error categories for retryable, non-retryable, quarantine, reference inactive, conflict and budget/deadline outcomes in `src/data_platform/layer2/processing_workflow/domain/errors.py` [L2-M01-BR02, L2-M01-BR21–L2-M01-BR23, L2-M01-AC14]
- [X] T022 [D] Export only framework-free M01 domain types in `src/data_platform/layer2/processing_workflow/domain/__init__.py` [L2-M01-AC11]

**Domain checkpoint**: T014–T022 encode all state transitions and invariants without Pydantic,
FastAPI, SQLAlchemy, Celery, Redis or provider SDK dependencies. This checkpoint blocks T023.

## Phase 3 — Application and ports

- [X] T023 [A] Define organization-scoped inbox, semantic-key, run, snapshot, step, checkpoint, decision, control, delivery, receipt and projection repository protocols plus atomic unit-of-work semantics in `src/data_platform/layer2/processing_workflow/ports/persistence.py` [L2-M01-BR08, L2-M01-BR14–L2-M01-BR17, L2-M01-BR23, L2-M01-NFR01, L2-M01-NFR03]
- [X] T024 [P] [A] Define JSON command/status transport and durable outbox publication protocols without broker-specific types in `src/data_platform/layer2/processing_workflow/ports/messaging.py` [L2-M01-BR16–L2-M01-BR17, L2-M01-NFR03]
- [X] T025 [P] [A] Define versioned policy-resolution protocol that resolves once before snapshot sealing in `src/data_platform/layer2/processing_workflow/ports/policy.py` [L2-M01-BR09, L2-M01-AC04]
- [X] T026 [P] [A] Define deterministic UTC clock, lease interval and ID generation protocols in `src/data_platform/layer2/processing_workflow/ports/clock.py` [L2-M01-BR04, L2-M01-BR15, L2-M01-BR21, L2-M01-NFR08]
- [X] T027 [P] [A] Define redacted audit/evidence sink protocol for state-changing decisions in `src/data_platform/layer2/processing_workflow/ports/audit.py` [L2-M01-NFR02, L2-M01-NFR06]
- [X] T028 [A] Export the complete port surface without infrastructure implementations in `src/data_platform/layer2/processing_workflow/ports/__init__.py` [L2-M01-AC11]
- [X] T029 [A] Define internal application command/query/result dataclasses that carry identities and references only in `src/data_platform/layer2/processing_workflow/application/models.py` [L2-M01-BR13, L2-M01-NFR02]
- [X] T030 [P] [A] Implement uniform organization authorization and non-disclosing not-found/conflict behavior in `src/data_platform/layer2/processing_workflow/application/authorization.py` [L2-M01-NFR01]
- [X] T031 [A] Implement transactional manifest consumption, transport/semantic dedupe, quarantine, snapshot creation and prior-receipt return in `src/data_platform/layer2/processing_workflow/application/commands/consume_manifest.py` [L2-M01-BR01–L2-M01-BR10, L2-M01-BR22, L2-M01-AC01, L2-M01-AC08]
- [X] T032 [A] Implement dependency evaluation, conditional activation, M08 gating, lease/fence allocation and atomic outbox command intent in `src/data_platform/layer2/processing_workflow/application/commands/dispatch_ready_steps.py` [L2-M01-BR10–L2-M01-BR16, L2-M01-BR18–L2-M01-BR21]
- [X] T033 [A] Implement status ingestion with contract/binding/revision/fence validation and atomic checkpoint/artifact/evidence/effect linkage in `src/data_platform/layer2/processing_workflow/application/commands/apply_step_status.py` [L2-M01-BR12–L2-M01-BR17, L2-M01-BR22]
- [X] T034 [A] Implement idempotent pause, resume, cancel and terminal replay control use cases with expected revisions and immutable first outcomes in `src/data_platform/layer2/processing_workflow/application/commands/control_run.py` [L2-M01-BR18–L2-M01-BR20, L2-M01-BR23, L2-M01-AC15]
- [X] T035 [A] Implement bounded expired-lease recovery that preserves checkpoint/effect identity and increments fencing tokens in `src/data_platform/layer2/processing_workflow/application/commands/recover_leases.py` [L2-M01-BR15–L2-M01-BR17, L2-M01-BR21, L2-M01-NFR08]
- [X] T036 [P] [A] Implement organization-scoped paginated run/step/history queries with a hard page limit of 200 in `src/data_platform/layer2/processing_workflow/application/queries/read_runs.py` [L2-M01-NFR01, L2-M01-NFR07]
- [X] T037 [A] Export application use cases and models without importing adapters in `src/data_platform/layer2/processing_workflow/application/__init__.py` [L2-M01-AC11]

**Application checkpoint**: T023–T037 depend only on domain, public contracts and ports; no Layer 1
internal/table/provider-read port exists. This checkpoint blocks T038.

## Phase 4 — Infrastructure and adapters

- [X] T038 [I] Define SQLAlchemy metadata and tenant-bound `layer2_processing.m01_*` models for every entity in `data-model.md`, excluding payload/secret JSON escape hatches, in `src/data_platform/layer2/processing_workflow/infrastructure/db/models.py` [L2-M01-NFR01–L2-M01-NFR03]
- [ ] T039 [I] Implement compare-and-set, tenant-first repositories, semantic uniqueness, append-only decisions and effect-receipt conflict handling in `src/data_platform/layer2/processing_workflow/infrastructure/db/repositories.py` [L2-M01-BR08, L2-M01-BR14–L2-M01-BR17, L2-M01-BR23]
- [X] T040 [I] Implement transaction boundaries that atomically persist intake/state/decision/outbox operations in `src/data_platform/layer2/processing_workflow/infrastructure/db/unit_of_work.py` [L2-M01-BR08, L2-M01-BR17, L2-M01-NFR03]
- [X] T041 [P] [I] Implement organization-scoped, bounded read-model projections that never expose ORM rows in `src/data_platform/layer2/processing_workflow/infrastructure/db/projections.py` [L2-M01-NFR01, L2-M01-NFR02]
- [X] T042 [I] Export M01 database metadata and adapters for module-local composition only in `src/data_platform/layer2/processing_workflow/infrastructure/db/__init__.py` [L2-M01-AC11]
- [X] T043 [I] Create forward revision `l2m01_0001_processing_workflow` with tenant-first keys, original-run uniqueness, immutable snapshot/effect constraints and worker indexes in `migrations/layer2/versions/l2m01_0001_processing_workflow.py` [L2-M01-BR08, L2-M01-BR14–L2-M01-BR17, L2-M01-NFR01, L2-M01-NFR03]
- [X] T044 [I] Register only M01-owned metadata with the independent Layer 2 Alembic environment while preserving its separate version table in `migrations/layer2/env.py` [L2-M01-AC11]
- [X] T045 [P] [I] Implement strict public-contract JSON serialization/deserialization with unknown-major quarantine and prohibited-field rejection in `src/data_platform/layer2/processing_workflow/infrastructure/messaging/serialization.py` [L2-M01-BR02, L2-M01-BR13, L2-M01-NFR02]
- [X] T046 [I] Implement inbox/status/control consumers and outbox publisher adapters over the existing at-least-once transport in `src/data_platform/layer2/processing_workflow/infrastructure/messaging/adapters.py` [L2-M01-BR08, L2-M01-BR16–L2-M01-BR17, L2-M01-BR23]
- [X] T047 [I] Implement bounded outbox claiming, publish retry, acknowledgement and abandonment behavior in `src/data_platform/layer2/processing_workflow/infrastructure/messaging/dispatcher.py` [L2-M01-BR16–L2-M01-BR17, L2-M01-BR21, L2-M01-NFR04]
- [X] T048 [I] Export messaging adapters without exposing transport clients through public contracts in `src/data_platform/layer2/processing_workflow/infrastructure/messaging/__init__.py` [L2-M01-AC11]
- [X] T049 [P] [I] Implement immutable version/checksum policy lookup with deterministic defaults for tests and local checkpoints in `src/data_platform/layer2/processing_workflow/infrastructure/policy_catalog.py` [L2-M01-BR09–L2-M01-BR12, L2-M01-AC04]
- [X] T050 [P] [I] Implement bounded lease-expiry scanning through persistence ports without provider or Layer 1 access in `src/data_platform/layer2/processing_workflow/infrastructure/recovery.py` [L2-M01-BR15, L2-M01-BR21, L2-M01-NFR08]

**Persistence checkpoint**: T038–T050 are complete and T043/T044 have passed fresh and repeatable
migration verification before any database-backed integration or worker test starts.

## Phase 5 — Worker and composition surfaces

- [X] T051 [S] Implement module-local worker entrypoints for manifest intake, step status, control, dispatch and recovery using application use cases only in `src/data_platform/layer2/processing_workflow/workers/tasks.py` [L2-M01-NFR03, L2-M01-NFR04]
- [X] T052 [S] Define explicit M01 queue/consumer registration that is inert unless the M01 runtime capability is enabled in `src/data_platform/layer2/processing_workflow/workers/registration.py` [L2-M01-AC11]
- [X] T053 [S] Export worker registration without side-effectful global mounting in `src/data_platform/layer2/processing_workflow/workers/__init__.py` [L2-M01-AC11]
- [X] T054 [S] Build the M01 module composition root from ports/adapters and require both CP-L2-00 plus an explicit M01 capability in `src/data_platform/layer2/processing_workflow/composition.py` [L2-M01-AC11]
- [X] T055 [S] Extend Layer 2 composition with an opt-in M01 composition field while keeping `business_runtime_mounted=False` and production fail-closed by default in `src/data_platform/layer2/composition.py` [L2-M01-AC11]
- [X] T056 [S] Document implemented versus deferred M01 surfaces, the absence of a new HTTP/UI API, and the still-closed global bootstrap gate in `src/data_platform/layer2/processing_workflow/README.md` [L2-M01-NFR09]

**Surface checkpoint**: module-local composition can be constructed and tested, but no task adds
M01 imports, queues, consumers, workers or migrations to `src/data_platform/bootstrap.py` or the
global worker/migration runner. Global activation remains a post-CP-L2-01 approval action.

## Phase 6 — Verification

- [X] T057 [P] [T] Add semantic intake/effect key golden vectors, binding variations and collision tests in `tests/layer2/unit/processing_workflow/test_identifiers.py` [L2-M01-BR07, L2-M01-BR16]
- [X] T058 [P] [T] Add complete valid/invalid intake matrix for versions, bindings, references, missing/ineligible/conflicting assets, data kinds and MIME types in `tests/layer2/unit/processing_workflow/test_intake.py` [L2-M01-BR01–L2-M01-BR06, L2-M01-BR05, L2-M01-BR22, L2-M01-AC08]
- [X] T059 [P] [T] Add exact MongoDB and Drive PDF/DOCX/TXT DAG, conditional-branch, M08-gate and acyclicity tests in `tests/layer2/unit/processing_workflow/test_snapshots.py` [L2-M01-BR09–L2-M01-BR13, L2-M01-AC02–L2-M01-AC04, L2-M01-AC03, L2-M01-AC13]
- [X] T060 [P] [T] Add exhaustive legal/illegal/terminal run transition, revision, pause/resume/cancel and replay tests in `tests/layer2/unit/processing_workflow/test_runs.py` [L2-M01-BR14, L2-M01-BR18–L2-M01-BR21]
- [X] T061 [P] [T] Add exhaustive step transition, dependency, retry-budget, lease and fencing-token tests in `tests/layer2/unit/processing_workflow/test_steps.py` [L2-M01-BR11–L2-M01-BR17, L2-M01-BR21]
- [X] T062 [P] [T] Add 100-delivery semantic dedupe and same-event-ID/different-digest application tests in `tests/layer2/unit/processing_workflow/test_consume_manifest.py` [L2-M01-BR08, L2-M01-AC01]
- [X] T063 [P] [T] Add status ordering, stale-token no-op, effect-receipt reuse, checkpoint and reference-revoked application tests in `tests/layer2/unit/processing_workflow/test_apply_step_status.py` [L2-M01-BR15–L2-M01-BR17, L2-M01-BR22]
- [X] T064 [P] [T] Add 100-redelivery pause/resume/cancel/replay, conflict and changed-input rejection tests in `tests/layer2/unit/processing_workflow/test_control_run.py` [L2-M01-BR18–L2-M01-BR20, L2-M01-BR23, L2-M01-AC06, L2-M01-AC07, L2-M01-AC09, L2-M01-AC15]
- [X] T065 [P] [T] Add deadline, per-step/total-budget and all five error-class path tests in `tests/layer2/unit/processing_workflow/test_error_policy.py` [L2-M01-BR21–L2-M01-BR22, L2-M01-AC14]
- [ ] T066 [T] Add fresh/repeated upgrade, exact head, object ownership, unknown-head rejection and forward-rollback preservation tests in `tests/layer2/integration/processing_workflow/test_migrations.py` [L2-M01-NFR03]
- [ ] T067 [P] [T] Add PostgreSQL uniqueness, tenant keys, compare-and-set, inbox/outbox atomicity, immutable snapshot and effect-conflict tests in `tests/layer2/integration/processing_workflow/test_persistence.py` [L2-M01-BR08, L2-M01-BR14–L2-M01-BR17, L2-M01-BR23, L2-M01-NFR01, L2-M01-NFR03]
- [X] T068 [P] [T] Add outbox redelivery, lost acknowledgement, bounded retry and command identity/effect-key continuity tests in `tests/layer2/integration/processing_workflow/test_messaging.py` [L2-M01-BR16–L2-M01-BR17, L2-M01-BR21, L2-M01-NFR04]
- [X] T069 [P] [T] Add lease-expiry race, higher-token recovery and stale-worker rejection tests in `tests/layer2/integration/processing_workflow/test_recovery.py` [L2-M01-BR15, L2-M01-BR17, L2-M01-NFR05, L2-M01-NFR08, L2-M01-AC10]
- [X] T070 [P] [T] Add module-local capability gate, dependency injection and no-global-bootstrap-mount tests in `tests/layer2/integration/processing_workflow/test_composition.py` [L2-M01-AC11]
- [X] T071 [T] Add deterministic protocol consumers for M02/M03/M04/M05/M06/M07/M08 that return only versioned status/reference fixtures and contain no business algorithm in `tests/layer2/fixtures/processing_workflow/protocol_consumers.py` [L2-M01-BR10–L2-M01-BR13, L2-M01-BR17]
- [ ] T072 [T] Add CP-L2-01 canonical MongoDB/Drive routing, quarantine, 100-delivery, control and replay scenarios in `tests/layer2/e2e/checkpoints/test_cp_l2_01.py` [L2-M01-AC01–L2-M01-AC04, L2-M01-AC06–L2-M01-AC09, L2-M01-AC14–L2-M01-AC15]
- [ ] T073 [T] Add crash injection at intake commit, publish, external-effect, status and acknowledgement boundaries with zero duplicate effects in `tests/layer2/e2e/checkpoints/test_cp_l2_01_recovery.py` [L2-M01-BR17, L2-M01-NFR03–L2-M01-NFR05, L2-M01-AC05, L2-M01-AC10]
- [X] T074 [T] Add CP-L2-02 boundary-only tests for M04 artifact references, sealed branch activation and M08 gating without claiming M04 correctness in `tests/layer2/e2e/checkpoints/test_cp_l2_02_boundary.py` [L2-M01-BR11–L2-M01-BR13, L2-M01-AC13]
- [ ] T075 [P] [T] Add cross-organization ingress/control/status/query denial and non-disclosing error tests in `tests/layer2/security/processing_workflow/test_organization_isolation.py` [L2-M01-NFR01]
- [ ] T076 [P] [T] Add raw document/bytes/text/normalized-record/embedding/credential canaries across contracts, database, broker, audit, logs and projections in `tests/layer2/security/processing_workflow/test_payload_and_secret_exclusion.py` [L2-M01-BR13, L2-M01-NFR02, L2-M01-AC12]
- [X] T077 [P] [T] Extend architecture assertions for framework-free M01 domain, public-only L1 imports, no provider readers/SDKs, no Layer 1 SQL, module boundaries and closed global bootstrap in `tests/architecture/test_boundaries.py` [L2-M01-AC11]
- [ ] T078 [P] [T] Add 1,000-asset p99 intake, 200-row pagination and one-lease-interval recovery budget tests in `tests/layer2/performance/processing_workflow/test_bounded_workload.py` [L2-M01-NFR07, L2-M01-NFR08]
- [ ] T079 [T] Run contract, unit, integration, E2E, security, performance, architecture, Ruff, mypy, repository coverage and `git diff --check` commands from `specs/006-l2-m01-processing-orchestrator/quickstart.md`, recording failures/skips/xfails rather than weakening gates [L2-M01-NFR07, L2-M01-NFR09]

**Verification checkpoint**: T057–T079 pass without skip/xfail being counted as evidence; domain/
application branch coverage is at least 90%, repository-wide coverage remains at least 85%, and
all failures are resolved or explicitly keep the checkpoint non-PASS.

## Phase 7 — Traceability and evidence

- [ ] T080 [E] Replace planned targets with implemented paths, task/test identifiers and actual results for every BR/NFR/AC in `specs/006-l2-m01-processing-orchestrator/traceability.md` [L2-M01-BR01–L2-M01-BR23, L2-M01-NFR01–L2-M01-NFR09, L2-M01-AC01–L2-M01-AC15]
- [X] T081 [E] Record exact commit, environment, migration heads, canonical fixture checksums, commands/results, coverage, warning/skip/xfail counts and remaining live/deferred acceptance in `integration/layer2/evidence/cp-l2-01-processing-orchestrator-2026-10-26.md` [L2-M01-NFR09]
- [X] T082 [E] Update M01 contract maturity only to the level proven by producer/consumer and drift evidence in `integration/layer2/contract-registry.md` [L2-M01-NFR09]
- [X] T083 [E] Add M01 requirement/test/evidence links and preserve the distinction between M01 orchestration and downstream module correctness in `integration/layer2/traceability.md` [L2-M01-AC11, L2-M01-AC13]
- [X] T084 [E] Update CP-L2-01 status strictly from T081 evidence and keep CP-L2-02 pending unless separately specified M04 compatibility evidence exists in `integration/layer2/checkpoints.md` [L2-M01-NFR09]
- [X] T085 [E] Reconcile implemented/deferred items and activation prerequisites without adding global runtime wiring in `specs/006-l2-m01-processing-orchestrator/quickstart.md` [L2-M01-AC11]

**Evidence checkpoint**: evidence is written last. CP-L2-01 may be marked PASS only if every
required gate is proven by T081. CP-L2-02 remains `NOT STARTED`/`PENDING` until the separately owned
M04 contract and consumer compatibility exist; a passing M01 boundary fixture is insufficient.

## Dependencies

- **Contract gate**: T001 → T002–T005; T001–T005 → T006–T009; T006–T009 → T010–T013.
- **Domain gate**: T001–T013 → T014–T016; T014–T016 → T017–T022.
- **Application/ports gate**: T014–T022 → T023–T030; T023–T030 → T031–T037.
- **Infrastructure gate**: T023–T037 → T038–T050; specifically T038 → T039–T044 and T024/T029 → T045–T048.
- **Surface gate**: T038–T050 → T051–T056; T051–T054 → T055; no surface task authorizes global bootstrap wiring.
- **Test gate**: T043–T044 → T066; T038–T050 → T067–T069; T051–T056 → T070; T001–T056 → T071–T078; T057–T078 → T079.
- **Evidence gate**: T079 → T080–T085; T080–T083 → T084; T084 never overrides missing evidence.

## Parallel opportunities

- After T001, contract model tasks T002–T005 may proceed in parallel; T010 and T011 may proceed in
  parallel after their respective runtime contracts and registry are ready.
- After the contract checkpoint, T015 and T016 may proceed in parallel with T014; T018, T019 and
  T021 may proceed in parallel after their value dependencies are stable.
- Ports T024–T027 and authorization T030 may proceed in parallel after the domain checkpoint.
- Database projection T041, serializer T045, policy catalog T049 and recovery scanner T050 touch
  separate adapters and may proceed in parallel after their listed ports/domain prerequisites.
- Unit tests T057–T065, security tests T075–T076, architecture tests T077 and bounded performance
  tests T078 touch separate files and may proceed in parallel after their implementation targets.
- Evidence tasks T080–T083 may be drafted in parallel only after T079; checkpoint status T084 waits
  for their reconciled results.

## Requirement coverage audit

| Requirement set | Implementation tasks | Verification/evidence tasks |
| --- | --- | --- |
| L2-M01-BR01–BR06 | T003, T006, T015, T016, T031, T045 | T011, T058, T072, T080–T084 |
| L2-M01-BR07–BR08 | T014, T023, T031, T039–T040 | T057, T062, T067, T072, T080–T084 |
| L2-M01-BR09–BR13 | T001, T016–T017, T029, T032–T033, T049 | T059, T071–T074, T076–T077, T080–T084 |
| L2-M01-BR14–BR17 | T003, T014, T018–T019, T023–T024, T032–T035, T039–T040, T046–T050 | T057, T060–T063, T067–T069, T073, T080–T084 |
| L2-M01-BR18–BR23 | T004, T018–T019, T021, T023, T026, T034–T035, T039, T046–T050 | T060–T065, T069, T072–T073, T080–T084 |
| L2-M01-NFR01–NFR03 | T001, T005, T020, T023, T027, T029–T031, T038–T041, T046, T051 | T067, T072–T077, T080–T084 |
| L2-M01-NFR04–NFR06 | T016, T018–T020, T024, T026–T027, T032–T035, T039–T040, T047, T050–T051 | T060–T065, T068–T069, T073, T080–T084 |
| L2-M01-NFR07–NFR09 | T001, T005–T009, T013, T036, T050, T056 | T010–T012, T078–T085 |
| L2-M01-AC01–AC05 | T014–T019, T023–T033, T038–T050 | T058–T063, T067–T073, T080–T084 |
| L2-M01-AC06–AC10 | T018–T019, T023, T026, T032–T035, T039–T050 | T060–T065, T067–T073, T080–T084 |
| L2-M01-AC11–AC15 | T001–T009, T013, T017, T020–T030, T032–T056 | T010–T012, T059, T065, T070–T079, T080–T085 |

## Done when

- [ ] Every task has a unique ID, architecture label, concrete action and exact repository path.
- [ ] Contracts precede consumers; domain precedes use cases; ports precede adapters; migration
      verification precedes database-backed integration tests; evidence is last.
- [ ] Every `L2-M01-BRxx`, `L2-M01-NFRxx` and `L2-M01-ACxx` maps to implementation, verification
      and evidence tasks.
- [ ] No skipped/xfail test, DRAFT contract, protocol fixture, local adapter or placeholder is
      represented as downstream business completion or production readiness.
- [ ] No task restores legacy Layer 2, implements M02–M08 algorithms, reads business payload in
      M01, queries Layer 1 tables, or mounts M01 into the global runtime before approval.

## P2 full-pipeline wiring delta (2026-11-08)

- [X] T086 [D] Add immutable `INTERMEDIATE_ONLY`/`FINAL_PUBLISH`, M07 input-profile and dependency preflight invariants in `src/data_platform/layer2/processing_workflow/domain/policy.py` and `src/data_platform/layer2/processing_workflow/domain/snapshots.py`.
- [X] T087 [A] Require an exact final-manifest reference before a `FINAL_PUBLISH` run may terminalize successfully in `src/data_platform/layer2/processing_workflow/application/propagation.py`.
- [X] T088 [S] Add fail-closed M06–M08 runtime bindings, readiness, full-policy selection, dispatcher routes and conditional shared-worker registration to `src/data_platform/bootstrap.py`, `src/data_platform/layer2/composition.py` and `src/data_platform/layer2/worker_registry.py`.
- [X] T089 [T] Prove full DAG dependency selection, one run-level M08 gate, exact extended queue registration and real composition-root startup in `tests/layer2/unit/processing_workflow/test_snapshots.py`, `tests/layer2/unit/test_worker_registry.py` and `tests/unit/foundation/test_process_shells.py`.
- [ ] T090 [T] Execute API→broker→separate worker→PostgreSQL handoff for M06–M08 without skips; blocked until the isolated broker/database profile and concrete owner command adapters are configured.

## P4 final-completion consumer delta (2026-11-08)

- [X] T091 [A] Verify run/generation/manifest checksum/publication key/receipt root against the public authoritative M08 PUBLISHED binding before applying final completion.
- [X] T092 [T] Verify a published required artifact set is consumed as SUCCEEDED and unpublished/revoked bindings remain invisible.
- [ ] T093 [S] Register the completion consumer on the real M08 outbox/broker route and persist through the M01 workflow UoW; blocked with M08 T165.

## P7 Windows-local pipeline performance hardening (2026-11-14)

- [X] T094 [S] Add queue-scoped worker CLI arguments and isolate M01 control, M02, M03, M04, M05 and maintenance queues in `src/data_platform/bootstrap.py` and `scripts/dev_management.py`.
- [X] T095 [I] Route recovery and Layer 1 publication reconciliation through the dedicated maintenance queue with bounded expiry in `src/data_platform/bootstrap.py`.
- [X] T096 [A] Add organization/root-bound replay-lineage lookup so a run detail never projects up to 200 unrelated runs in `src/data_platform/layer2/processing_workflow/ports/persistence.py` and `src/data_platform/layer2/processing_workflow/infrastructure/db/repositories.py`.
- [X] T097 [T] Verify Windows solo-process routing, configurable process bounds and launcher lifecycle in `tests/unit/foundation/test_migration_process_roles.py` and `tests/contract/foundation/test_management_entrypoint.py`.
- [X] T098 [E] Document the Windows-local worker topology and bounded overrides in `docs/runbooks/local-development.md` and `README.md`.

## Operator-controlled fresh restart (2026-11-15)

- [X] T099 [A] Distinguish checkpoint-reusing replay from operator-requested fresh restart while preserving the V1 control action in `src/data_platform/layer2/processing_workflow/application/commands/control_run.py`.
- [X] T100 [A] Reset every fresh-restart step to `PENDING` with a new semantic effect key so prior receipts cannot mark the new attempt complete.
- [X] T101 [T] Verify active-run supersession, safe replay receipt reuse and fresh-restart receipt isolation in `tests/layer2/unit/processing_workflow/test_control_run.py`.
- [X] T102 [A] Make operator cancellation terminalize every non-terminal step and the run atomically, clearing leases so `CANCEL_REQUESTED` cannot become a permanent state in `src/data_platform/layer2/processing_workflow/application/commands/control_run.py`.
- [X] T103 [T] Verify cancel produces `CANCELLED` run/steps and remains compatible with safe replay in `tests/layer2/unit/processing_workflow/test_control_run.py`.

## Operator process deletion (2026-11-15)

- [X] T104 [A] Add an organization-scoped application command that removes an entire replay lineage, its workflow snapshots, steps, checkpoints, deliveries, controls and semantic intake locks.
- [X] T105 [I] Implement atomic in-memory and PostgreSQL lineage deletion in `src/data_platform/layer2/processing_workflow/infrastructure/db/repositories.py` without deleting the Layer 1 manifest or provider data.
- [X] T106 [T] Verify lineage deletion removes every attempt and permits the same manifest event to be consumed again in `tests/layer2/unit/processing_workflow/test_control_run.py`.

## Manual cross-source M05 gate (2026-11-15)

- [X] T107 [D] Mark enabled M05 snapshot nodes as `MANUAL` so automatic source-local processing stops after M04.
- [X] T108 [A] Add a fail-closed cohort start command requiring at least two distinct active sources with every M04 step successful.
- [X] T109 [A] Permit only the explicit cohort command to dispatch manual M05 nodes while recovery and ordinary status continuation keep the gate closed.
- [X] T110 [T] Prove ordinary dispatch leaves M05 pending and explicit manual dispatch creates an M05 command.
- [X] T111 [S] Retry bounded concurrent continuation conflicts and bound per-process PostgreSQL pools for the local multi-worker runtime.
- [X] T112 [S] Preflight broker commands against the active run/step fence and discard deleted-process residue as `L2-M01-STALE-COMMAND` before expensive M02–M05 work.
- [X] T113 [S] Isolate M05 on one dedicated solo consumer so cohort sources update the organization-wide blocking index in deterministic queue order without cross-source lookup/add races.
- [X] T114 [S] Split Supabase database routing so migrations retain session mode on port 5432 while API, workers and scheduler use transaction mode on port 6543 with prepared statements and persistent client pooling disabled.
