---

description: "Dependency-ordered implementation tasks for F000 Project Bootstrap"
---

# Tasks: F000 — Project Bootstrap & Development Foundation

**Input**: Design documents from `/specs/001-project-bootstrap/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md),
[data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: F000 explicitly requires unit, contract, integration/smoke, security, architecture,
isolation and failure-path tests. Behavior tests in each story are created before the
corresponding implementation and must demonstrate failure for the missing behavior.

**Organization**: Tasks are grouped by user story. Setup and Foundational contain only shared
work that blocks multiple stories; business behavior remains in its owning story.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel with adjacent marked tasks because it changes different files
  and does not consume an incomplete adjacent task.
- **[Story]**: Maps the task to US1–US9 in [spec.md](./spec.md).
- Every task names the concrete file or artifact it changes.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Establish the pinned Python project and repository layout without implementing
feature behavior.

- [X] T001 Define CPython 3.12.11, exact runtime/dev dependency groups, package metadata, pytest coverage ≥85%, Ruff and mypy strict settings in `pyproject.toml`
- [X] T002 Generate and review the cross-platform exact dependency resolution in `uv.lock` and pin CPython in `.python-version`
- [X] T003 [P] Create the planned modular-monolith package skeleton and ownership markers in `src/data_platform/__init__.py`, `src/data_platform/shared/__init__.py`, `src/data_platform/foundation/__init__.py`, and `src/data_platform/bootstrap.py` without creating Layer 1–5 placeholder packages
- [X] T004 [P] Create test packages, shared fixtures and marker registration in `tests/conftest.py`, `tests/unit/__init__.py`, `tests/contract/__init__.py`, `tests/integration/__init__.py`, `tests/security/__init__.py`, and `tests/architecture/__init__.py`
- [X] T005 [P] Protect local config, generated secrets, evidence, coverage, Python and Compose artifacts in `.gitignore` and Docker build context exclusions in `.dockerignore`
- [X] T006 [P] Create the application image build with pinned `python:3.12.11-slim-bookworm`, non-root runtime user, one source tree and selectable API/worker entry command in `Dockerfile`

**Checkpoint**: A frozen dependency environment can be created and both source/test trees are
ready; no application behavior or future layer domain exists.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Implement contracts, configuration, persistence, process shells and composition
points used by every story.

**⚠️ CRITICAL**: Complete this phase before starting any user-story implementation.

### Foundational tests

- [X] T007 [P] Add behavior tests for UUID/correlation IDs, UTC clock, typed base errors and immutable build identity in `tests/unit/shared/test_kernel.py`
- [X] T008 [P] Add strict settings tests for required fields, secret-file loading, finite budget relationships and canonical database identity in `tests/unit/foundation/test_settings.py`
- [X] T009 [P] Add structured-log and redaction tests covering password-bearing URLs, bearer tokens, headers and raw exceptions in `tests/security/test_logging_redaction.py`
- [X] T010 [P] Add model invariant tests for smoke/audit fields, scoped unique key and terminal-state constraints in `tests/unit/foundation/test_persistence_models.py`

### Foundational implementation

- [X] T011 Implement UUID/correlation value objects, injectable UTC clock, typed base errors and application build identity in `src/data_platform/shared/kernel/identifiers.py`, `src/data_platform/shared/kernel/clock.py`, `src/data_platform/shared/kernel/errors.py`, and `src/data_platform/shared/kernel/build.py`
- [X] T012 [P] Implement versioned common error, correlation/context and build Pydantic contracts in `src/data_platform/shared/contracts/errors.py`, `src/data_platform/shared/contracts/context.py`, and `src/data_platform/shared/contracts/build.py`
- [X] T013 [P] Implement JSON logging, allowlisted context binding, operation duration and centralized redaction in `src/data_platform/shared/observability/logging.py` and `src/data_platform/shared/observability/redaction.py`
- [X] T014 Implement strict `EnvironmentConfiguration`, secret-file sources, finite budget validation and `DatabaseIdentity` canonicalization in `src/data_platform/foundation/infrastructure/configuration/settings.py`
- [X] T015 [P] Define application-owned ports for health probes, smoke persistence/publishing and audit append in `src/data_platform/foundation/application/ports/health.py`, `src/data_platform/foundation/application/ports/smoke.py`, and `src/data_platform/foundation/application/ports/audit.py`
- [X] T016 Implement synchronous SQLAlchemy engine/session lifecycle and declarative metadata scoped to `platform_core` in `src/data_platform/foundation/infrastructure/db/session.py`
- [X] T017 Implement `SmokeRun` and append-only `AuditEvent` persistence mappings with checks/indexes from the data model in `src/data_platform/foundation/infrastructure/db/models.py`
- [X] T018 Configure Alembic with custom `public.alembic_version_foundation` and create baseline `f000_0001` for `platform_core.smoke_runs` and `platform_core.audit_events` in `migrations/env.py` and `migrations/versions/f000_0001_foundation.py`
- [X] T019 [P] Configure the Celery application shell, JSON-only serialization, Redis broker timeouts, late acknowledgement, stable queue name and ignored result backend in `src/data_platform/foundation/infrastructure/queue/celery_app.py`
- [X] T020 [P] Create the FastAPI application/router shell with explicit docs URLs and lifespan hooks in `src/data_platform/foundation/api/app.py`
- [X] T021 Wire settings, clock, logging, DB session, queue publisher, application ports, FastAPI and Celery from the sole composition root in `src/data_platform/bootstrap.py`
- [X] T022 Create a safe argument-array command dispatcher with bounded subprocess handling and exact Compose project scoping in `scripts/dev.py`

**Checkpoint**: Foundation unit/security tests pass; API and worker process shells import
successfully; blank operational DB has a versioned foundation schema; no story endpoint works.

---

## Phase 3: User Story 1 — Khởi động dự án từ clean checkout (Priority: P1) 🎯 MVP

**Goal**: A new Developer can bootstrap, stop and restart all core services without manual
database/queue/container edits.

**Independent Test**: On a clean resource namespace, run documented prerequisite check and
bootstrap twice, stop/restart, and verify API/worker/operational DB/CRM DB/Redis processes and
revision survive without duplicate resources or SaaS credentials.

**Traceability**: FR-001, FR-002, FR-013, FR-017, FR-023; AC-001, AC-013, AC-023;
SC-001; NFR-001.

### Tests for User Story 1

- [X] T023 [P] [US1] Add doctor/bootstrap tests for missing prerequisite, invalid pinned version, occupied port and no-mutation failure in `tests/integration/test_bootstrap_preconditions.py`
- [X] T024 [P] [US1] Add clean bootstrap, second bootstrap, stop/start and restart acceptance tests with exact resource inventory assertions in `tests/integration/test_bootstrap_lifecycle.py`
- [X] T025 [P] [US1] Add image/process tests for non-root runtime, identical API/worker build identity and no heavy-platform dependency in `tests/integration/test_application_image.py`

### Implementation for User Story 1

- [X] T026 [US1] Define API, worker, operational PostgreSQL, CRM PostgreSQL and Redis services with separate volumes, core/edge networks, healthchecks and localhost-only API binding in `infra/compose.yml`
- [X] T027 [US1] Implement idempotent runtime-secret generation, safe file permissions and stable per-project reuse for bootstrap in `scripts/dev.py`
- [X] T028 [US1] Implement `doctor` checks for tool versions, resource identity, ports and cached/cold-start reporting without killing processes in `scripts/dev.py`
- [X] T029 [US1] Implement bounded `bootstrap/up/down/start/stop/restart/logs` orchestration, migration-before-readiness and exact-project cleanup behavior in `scripts/dev.py`
- [X] T030 [US1] Inject application version, source revision, build time and supported migration head consistently into API/worker image labels and runtime settings in `Dockerfile` and `src/data_platform/bootstrap.py`
- [X] T031 [US1] Execute the clean/repeat/restart suite and store sanitized machine-readable evidence with resource counts and elapsed budgets in `artifacts/f000/us1-bootstrap.json`

**Checkpoint**: US1 is demoable as the MVP infrastructure slice. Health detail and smoke
business behavior are added by later stories.

---

## Phase 4: User Story 2 — Kiểm tra trạng thái ứng dụng (Priority: P1)

**Goal**: Health accurately reports operational DB, migration and broker readiness with
consistent build/correlation/error contracts.

**Independent Test**: With a controlled operational revision, call health while all checks
pass, then independently stop DB/broker and introduce a revision mismatch; verify 200/503,
healthy/degraded/unhealthy policy, recovery and sanitized output without a working smoke task.

**Traceability**: FR-003, FR-004, FR-009, FR-010, FR-016, FR-020; AC-002, AC-003,
AC-016; SC-002; NFR-005, NFR-006.

### Tests for User Story 2

- [X] T032 [P] [US2] Add contract tests for `GET /health`, correlation header/body, build identity and common error schemas against `specs/001-project-bootstrap/contracts/openapi.yaml` in `tests/contract/test_health_contract.py`
- [X] T033 [P] [US2] Add unit tests for healthy/degraded/unhealthy aggregation and explicit worker/CRM scope exclusions in `tests/unit/foundation/test_health_policy.py`
- [X] T034 [P] [US2] Add real DB/broker outage, timeout, revision mismatch and dependency recovery tests in `tests/integration/test_health_failures.py`

### Implementation for User Story 2

- [X] T035 [P] [US2] Implement HealthObservation, fixed dependency-check and scope response models matching OpenAPI in `src/data_platform/foundation/contracts/health.py`
- [X] T036 [US2] Implement the health use case with parallel 2-second probes, 5-second overall budget and deterministic aggregation in `src/data_platform/foundation/application/use_cases/get_health.py`
- [X] T037 [P] [US2] Implement sanitized PostgreSQL query/revision and Redis PING probe adapters in `src/data_platform/foundation/infrastructure/health/probes.py`
- [X] T038 [US2] Implement correlation middleware plus framework-validation/typed-error mapping to the standard envelope in `src/data_platform/foundation/api/middleware.py` and `src/data_platform/foundation/api/errors.py`
- [X] T039 [US2] Expose localhost `GET /health`, generated `/docs` and `/openapi.json` with 200/503 semantics in `src/data_platform/foundation/api/routes/health.py`
- [X] T040 [US2] Run health contract/fault tests and record sanitized response/build/recovery evidence in `artifacts/f000/us2-health.json`

**Checkpoint**: US2 works with API + operational DB + Redis only and never implies worker
execution health.

---

## Phase 5: User Story 3 — Quản lý database schema bằng migration (Priority: P1)

**Goal**: Blank, repeated, concurrent and incompatible revision paths are safe and
observable without resetting data.

**Independent Test**: Apply the migration to a blank isolated operational DB, repeat twice,
run two upgrades concurrently, then test an incompatible head/old volume; CRM remains
untouched.

**Traceability**: FR-005, FR-016, FR-022; AC-004, AC-005, AC-017; SC-003.

### Tests for User Story 3

- [X] T041 [P] [US3] Add blank, repeated and exact current/expected head integration tests for `f000_0001` in `tests/integration/test_migration_lifecycle.py`
- [X] T042 [P] [US3] Add concurrent migration lock/wait/controlled-failure tests with one effective schema application in `tests/integration/test_migration_concurrency.py`
- [X] T043 [P] [US3] Add incompatible head, multiple head, interrupted migration and preserved old-volume tests in `tests/integration/test_migration_recovery.py`

### Implementation for User Story 3

- [X] T044 [US3] Implement a session advisory-lock migration runner with 10-second acquisition and 60-second overall budgets plus guaranteed unlock in `src/data_platform/foundation/infrastructure/db/migrations.py`
- [X] T045 [US3] Implement exact current/supported-head compatibility reporting that blocks schema-dependent operations in `src/data_platform/foundation/application/use_cases/check_migration.py`
- [X] T046 [US3] Route `migrate` and `migration-status` through the safe runner and render only redacted current/expected revisions in `scripts/dev.py`
- [X] T047 [US3] Integrate migration compatibility into API/worker startup and health without auto-stamp/drop/downgrade in `src/data_platform/bootstrap.py` and `src/data_platform/foundation/infrastructure/health/probes.py`
- [X] T048 [US3] Run migration lifecycle/concurrency/recovery tests and store revision/lock evidence in `artifacts/f000/us3-migrations.json`

**Checkpoint**: Migration is repeatable and concurrency-safe; mismatch blocks readiness while
preserving data.

---

## Phase 6: User Story 4 — Xác minh background worker (Priority: P1)

**Goal**: Submit and observe a durable, idempotent smoke run through API, Redis and worker,
including bounded duplicate, outage, crash and timeout behavior.

**Independent Test**: Submit a synthetic ping/UUID payload, observe queued→running→succeeded,
then exercise worker-down, duplicate/concurrent key, conflicting payload, publish ambiguity,
worker crash, retry exhaustion, deadline and late callback against isolated real dependencies.

**Traceability**: FR-006, FR-009, FR-020, FR-021; AC-006, AC-007, AC-018, AC-019,
AC-025; SC-004; NFR-005, NFR-006.

### Tests for User Story 4

- [X] T049 [P] [US4] Add state-transition, terminal immutability, attempt budget and deadline materialization tests in `tests/unit/foundation/test_smoke_state.py`
- [X] T050 [P] [US4] Add canonical payload fingerprint, scoped idempotency and same-key/different-payload tests in `tests/unit/foundation/test_smoke_idempotency.py`
- [X] T051 [P] [US4] Validate good/bad queue messages and producer/consumer compatibility against `specs/001-project-bootstrap/contracts/smoke-task.schema.json` in `tests/contract/test_smoke_message_contract.py`
- [X] T052 [P] [US4] Validate POST/GET status/result/error responses, unknown fields and unsupported version against OpenAPI in `tests/contract/test_smoke_api_contract.py`
- [X] T053 [P] [US4] Add happy path, worker-down/restore and publish-unconfirmed/recovery tests with real Redis/PostgreSQL in `tests/integration/test_smoke_delivery.py`
- [X] T054 [P] [US4] Add concurrent duplicate, conflicting payload, broker duplicate and one-effective-result tests in `tests/integration/test_smoke_idempotency.py`
- [X] T055 [P] [US4] Add worker kill/redelivery, transient retry exhaustion, deadline and late-completion tests in `tests/integration/test_smoke_recovery.py`

### Implementation for User Story 4

- [X] T056 [P] [US4] Implement versioned smoke request/status/result/failure and reference-only queue contracts in `src/data_platform/foundation/contracts/smoke.py`
- [X] T057 [US4] Implement transactional insert-or-fetch, scoped reads, atomic claim, attempt increment and terminal CAS repository operations in `src/data_platform/foundation/infrastructure/db/smoke_repository.py`
- [X] T058 [US4] Implement canonical JSON SHA-256, submit/recover conflict policy, status lookup and timeout materialization use cases in `src/data_platform/foundation/application/use_cases/smoke.py`
- [X] T059 [US4] Implement Celery publisher with logical run UUID as transport task ID, five-second/three-try publish budget and pending/published/unconfirmed updates in `src/data_platform/foundation/infrastructure/queue/smoke_publisher.py`
- [X] T060 [US4] Implement schema/context/checksum validation, atomic claim, deterministic pong/hash, bounded retry and terminal CAS in `src/data_platform/foundation/workers/smoke_task.py`
- [X] T061 [US4] Implement authorized POST/GET smoke routes with 200/202/400/404/409/422/503 behavior and Location/correlation headers in `src/data_platform/foundation/api/routes/smoke.py`
- [X] T062 [US4] Add bounded startup/GET reconciliation for expired queued/running rows without bulk replay or scheduler in `src/data_platform/foundation/application/use_cases/reconcile_smoke.py`
- [X] T063 [US4] Add correlation/task/state/attempt/duration/error structured events across submit, publish, execute and result in `src/data_platform/foundation/application/use_cases/smoke.py` and `src/data_platform/foundation/workers/smoke_task.py`
- [X] T064 [US4] Run all smoke contract/integration/recovery suites and store transition/attempt/deadline evidence in `artifacts/f000/us4-smoke.json`

**Checkpoint**: The complete API→DB→Redis→worker→DB→API diagnostic path is testable. It
guarantees one effective result, not exactly-once transport.

---

## Phase 7: User Story 5 — Chạy quality gate thống nhất (Priority: P1)

**Goal**: One local/CI command runs the same mandatory gates and detects each intentional
failure class.

**Independent Test**: Run the gate on a clean revision, then run isolated fixtures containing
one format, lint, type, unit, contract, config, secret and architecture violation; every
expected violation fails its gate and CI cannot mask it.

**Traceability**: FR-011, FR-012, FR-017, FR-023; AC-010, AC-011, AC-014; SC-005,
SC-006; NFR-004.

### Tests for User Story 5

- [X] T065 [P] [US5] Create isolated positive/negative format, lint, type and test fixtures plus expected exit assertions in `tests/gate_fixtures/python/bad_format.py`, `tests/gate_fixtures/python/bad_lint.py`, `tests/gate_fixtures/python/bad_type.py`, `tests/gate_fixtures/python/failing_test.py`, and `tests/integration/test_quality_gate.py`
- [X] T066 [P] [US5] Create malformed contract/config fixtures and expected gate failures in `tests/gate_fixtures/contracts/bad-openapi.yaml`, `tests/gate_fixtures/contracts/bad-smoke-task.schema.json`, and `tests/gate_fixtures/config/bad.env`
- [X] T067 [P] [US5] Create synthetic secret and architecture violations that assert detection without printing canary values in `tests/gate_fixtures/security/canary.env` and `tests/gate_fixtures/architecture/bad_import.py`

### Implementation for User Story 5

- [X] T068 [P] [US5] Implement reviewed-vs-generated OpenAPI semantic comparison and JSON Schema fixture validation in `scripts/verify_contracts.py`
- [X] T069 [P] [US5] Implement baseline architecture checks for framework imports in shared kernel/application and composition-root-only wiring in `scripts/check_architecture.py`
- [X] T070 [US5] Implement fail-fast `quality` orchestration for frozen lock, Ruff, mypy, tests/coverage, Compose config, secret and architecture/contract checks in `scripts/dev.py`
- [X] T071 [US5] Implement isolated `verify` stack lifecycle with random run ID, exact cleanup and scenario selection in `scripts/dev.py`
- [X] T072 [US5] Configure detect-secrets plugins/baseline for tracked code and synthetic canary verification in `.secrets.baseline`
- [X] T073 [US5] Create GitHub Actions quality/integration jobs that call the same `quality`/`verify` commands, use frozen dependencies, unique resources and commit-SHA-pinned actions in `.github/workflows/quality.yml`
- [X] T074 [US5] Run clean and negative gate suites locally and on an actual CI commit, then store JUnit/coverage/commit evidence in `artifacts/f000/us5-quality.json`

**Checkpoint**: Local and CI gates are behaviorally equivalent; each mandatory gate failure
causes the aggregate command to fail.

---

## Phase 8: User Story 6 — Cấu hình an toàn (Priority: P1)

**Goal**: Invalid config fails before mutation; runtime secret, identity/context, isolation,
redaction and audit controls hold across API/worker/error paths.

**Independent Test**: Start with missing/invalid/budget config, exercise valid and wrong
token/environment/tenant, then scan a synthetic canary across tracked files, DB, logs, task
message/result and API response; verify authorized access/audit and zero canary leaks.

**Traceability**: FR-007, FR-008, FR-009, FR-010, FR-014, FR-019; AC-008, AC-012,
AC-020, AC-026; SC-007, SC-008, SC-009; NFR-002.

### Tests for User Story 6

- [X] T075 [P] [US6] Add missing/wrong-type/non-finite budget, unsafe bind and secret-inline fail-fast tests in `tests/unit/foundation/test_configuration_security.py`
- [X] T076 [P] [US6] Add missing/bad token, wrong environment/tenant, cross-context 404 and constant-time verifier behavior tests in `tests/security/test_local_access.py`
- [X] T077 [P] [US6] Add allow/deny/failure audit assertions and append-only repository behavior tests in `tests/integration/test_audit_trail.py`
- [X] T078 [P] [US6] Add generated canary scan across repository, database, logs, queue capture, HTTP errors and smoke result in `tests/security/test_secret_canary.py`
- [X] T079 [P] [US6] Add two concurrent isolated test runs plus development-state preservation and unsafe-target rejection tests in `tests/integration/test_environment_isolation.py`

### Implementation for User Story 6

- [X] T080 [P] [US6] Implement runtime-generated opaque bearer verification, server-side actor mapping and required environment/tenant dependencies in `src/data_platform/foundation/api/security.py`
- [X] T081 [US6] Enforce actor/environment/tenant predicates before every smoke read/mutation and return non-disclosing 403/404 behavior in `src/data_platform/foundation/api/routes/smoke.py` and `src/data_platform/foundation/infrastructure/db/smoke_repository.py`
- [X] T082 [P] [US6] Implement append-only audit repository/use case and emit actor/action/target/context/result without payload or secret in `src/data_platform/foundation/infrastructure/db/audit_repository.py` and `src/data_platform/foundation/application/use_cases/audit.py`
- [X] T083 [US6] Apply audit and hardened redaction to accepted/denied smoke operations, worker failures and public error mapping in `src/data_platform/foundation/api/routes/smoke.py`, `src/data_platform/foundation/workers/smoke_task.py`, and `src/data_platform/foundation/api/errors.py`
- [X] T084 [US6] Publish a secret-free strict configuration template with file paths, local scope and finite defaults in `.env.example`
- [X] T085 [US6] Harden bootstrap/test secret directories, per-service grants, no-env token/password handling and exact isolation manifest in `infra/compose.yml` and `scripts/dev.py`
- [X] T086 [US6] Run config/access/audit/isolation/canary suites and store only sanitized counts/error codes in `artifacts/f000/us6-security.json`

**Checkpoint**: F000 has no production IAM, yet local operations are authenticated,
context-authorized, isolated, audited and secret-safe.

---

## Phase 9: User Story 7 — Tách operational database và CRM demo (Priority: P1)

**Goal**: Operational and CRM resources have independent identities/credentials/volumes;
only operational receives platform migration.

**Independent Test**: Inspect both resources, attempt same-target aliases and run migration;
identity collision is rejected before mutation, operational reaches F000 head and CRM remains
without platform schema or registration/seed.

**Traceability**: FR-002, FR-005, FR-014; AC-009, AC-024; SC-008.

### Tests for User Story 7

- [X] T087 [P] [US7] Add canonical same-target alias, label-only difference and distinct-target validation tests in `tests/unit/foundation/test_database_identity.py`
- [X] T088 [P] [US7] Add real two-service identity/credential/volume separation and CRM-no-migration assertions in `tests/integration/test_database_separation.py`
- [X] T089 [P] [US7] Add pre-mutation rejection proof for operational/CRM identity collision in `tests/integration/test_database_collision_guard.py`

### Implementation for User Story 7

- [X] T090 [US7] Enforce normalized host/port/database inequality before DB engine creation or migration in `src/data_platform/foundation/infrastructure/configuration/settings.py`
- [X] T091 [US7] Expose redacted resource purpose/identity diagnostics and CRM provisioning status without source connection testing in `scripts/dev.py`
- [X] T092 [US7] Run separation/collision/migration tests and store redacted resource IDs plus schema inventories in `artifacts/f000/us7-databases.json`

**Checkpoint**: F001 can treat CRM as an external demo source without confusing operational
state or reusing its credentials.

---

## Phase 10: User Story 8 — Codebase mở rộng được cho 5 layer (Priority: P2)

**Goal**: Automated boundaries preserve the platform namespace and allow F001/later layers
without moving existing code or importing internal/framework code illegally.

**Independent Test**: Run positive and negative AST fixtures for API→application→shared,
application→infrastructure, framework→kernel/application and internal cross-layer imports;
review an F001 extension fixture without adding placeholder production layers.

**Traceability**: FR-015; AC-021; SC-010; NFR-003.

### Tests for User Story 8

- [X] T093 [P] [US8] Add allowed foundation dependency and forbidden reverse/framework import fixtures in `tests/architecture/fixtures/foundation/allowed_dependency.py`, `tests/architecture/fixtures/foundation/forbidden_reverse.py`, and `tests/architecture/fixtures/foundation/forbidden_framework.py`
- [X] T094 [P] [US8] Add synthetic Layer 1/2 public-contract and forbidden internal cross-layer import fixtures in `tests/architecture/fixtures/layers/allowed_public_contract.py` and `tests/architecture/fixtures/layers/forbidden_internal_import.py`
- [X] T095 [P] [US8] Add checker tests asserting exact violating import path/rule and clean fixture acceptance in `tests/architecture/test_boundaries.py`

### Implementation for User Story 8

- [X] T096 [US8] Extend AST architecture rules for API/workers→application, infrastructure-port implementation, internal cross-layer bans and public-contract allowances in `scripts/check_architecture.py`
- [X] T097 [US8] Define foundation public exports/owner without exposing ORM/repository/Celery internals in `src/data_platform/foundation/contracts/__init__.py` and `src/data_platform/shared/contracts/__init__.py`
- [X] T098 [US8] Document current dependency graph, shared admission rule, layer ownership and F001 extension path in `docs/architecture/boundaries.md`
- [X] T099 [US8] Integrate the extended fixtures into the mandatory architecture gate and record zero-root-move F001 review evidence in `artifacts/f000/us8-architecture.json`

**Checkpoint**: Boundary violations fail automatically; production source still contains no
empty Layer 1–5 packages.

---

## Phase 11: User Story 9 — Tài liệu vận hành cho Developer (Priority: P2)

**Goal**: A new Developer has one verified entry point for bootstrap, migration, health,
Swagger, smoke, gates, logs, restart and troubleshooting.

**Independent Test**: A Developer who did not author the guide executes every command on clean
Linux and Windows/WSL2 environments and records zero undocumented/manual resource edits.

**Traceability**: FR-004, FR-018, FR-020, FR-023; AC-015, AC-022; SC-001, SC-011.

### Tests for User Story 9

- [X] T100 [P] [US9] Add documentation tests that extract every local runbook command, verify CLI help/subcommand existence and reject stale/fake commands in `tests/contract/test_runbook_commands.py`
- [X] T101 [P] [US9] Add generated Swagger/OpenAPI example/version parity tests for health and smoke operations in `tests/contract/test_api_documentation.py`

### Implementation for User Story 9

- [X] T102 [US9] Create the repository onboarding entry point with prerequisites and links to the single runbook/API docs in `README.md`
- [X] T103 [US9] Write and execute setup, bootstrap, migration, health, docs, smoke, quality, logs, restart and stop procedures from the planned guide in `docs/runbooks/local-development.md`
- [X] T104 [P] [US9] Record tested Python/package/image/Compose/GitHub Action versions, manifest digests and supported platform matrix in `docs/version-matrix.md`
- [X] T105 [P] [US9] Document port/config/dependency/revision/worker failure diagnosis and data-preserving recovery in `docs/runbooks/troubleshooting.md`
- [X] T106 [US9] Implement sanitized evidence generation and validate every command in `specs/001-project-bootstrap/quickstart.md` through `scripts/dev.py`
- [ ] T107 [P] [US9] Have an independent reviewer perform the Linux clean-bootstrap walkthrough and record platform/commit/time/intervention evidence in `artifacts/f000/us9-linux-walkthrough.json`
- [ ] T108 [P] [US9] Have an independent reviewer perform the WSL2/Docker Desktop clean-bootstrap walkthrough and record platform/commit/time/intervention evidence in `artifacts/f000/us9-wsl2-walkthrough.json`
- [ ] T109 [US9] Correct any documentation/runtime mismatch found by walkthroughs and store the final documentation verification result in `artifacts/f000/us9-documentation.json`

**Checkpoint**: Docs and generated API description match runtime; AC-015 is supported by
independent evidence rather than author assertion.

---

## Phase 12: Polish & Cross-Cutting Verification

**Purpose**: Close traceability and run final F000 gates without expanding feature scope.

- [X] T110 [P] Build an FR-001–FR-023 and AC-001–AC-026 test/evidence traceability matrix in `artifacts/f000/traceability.md`
- [X] T111 [P] Audit every Python dependency, base/service image and GitHub Action for exact lock/digest/SHA consistency and record results in `artifacts/f000/supply-chain.json`
- [X] T112 [P] Run the final secret/PII canary scan across tracked files, operational DB, logs, queue capture, API and artifacts; store zero-leak counts in `artifacts/f000/final-security.json`
- [ ] T113 Run `quality` and full isolated `verify` from a clean CI-equivalent environment and store JUnit, coverage, Compose inventory and exit results in `artifacts/f000/final-gates.json`
- [ ] T114 Measure cached bootstrap, health, migration lock/total, publish, worker and shutdown budgets on the reference profile and store results in `artifacts/f000/performance.json`
- [X] T115 Review implementation against all 15 constitution principles and F000 out-of-scope list, recording no exception or an approved ADR reference in `artifacts/f000/constitution-check.md`
- [X] T116 Confirm no Source Registry, DataAsset, connector, Airbyte/OpenMetadata, LLM/MCP, production IAM, Layer 2–5 logic or placeholder layer package entered the change in `artifacts/f000/scope-audit.md`
- [ ] T117 Run the final end-to-end path from `specs/001-project-bootstrap/quickstart.md` and record the release-candidate commit plus all artifact checksums in `artifacts/f000/release-evidence.json`

**Checkpoint**: All applicable DoD items, 23 FRs, 26 ACs and 11 SCs have linked passing
evidence; F000 is ready for analyze/implementation review and F001 planning.

---

## Dependencies & Execution Order

### Phase dependencies

1. **Phase 1 Setup** has no dependency.
2. **Phase 2 Foundational** depends on Phase 1 and blocks every user story.
3. **US1, US2 and US3** can begin after Foundation; completing their real integration
   checkpoints is easiest in order US1 → US2 → US3.
4. **US4** requires US1's real Compose stack and the foundational operational schema; its
   migration/readiness assertions consume US3.
5. **US5** may build gate tooling after Foundation, but its completion evidence must include
   all stories selected for the delivery.
6. **US6** requires US2 error/context foundations and US4 smoke routes/repository.
7. **US7** requires US1 Compose/config and must complete before F001.
8. **US8** can build fixtures after Foundation; it extends the architecture gate from US5.
9. **US9** documents and walks through the final behavior, so it follows US1–US8.
10. **Phase 12** follows all nine story checkpoints.

### User-story dependency graph

```text
Setup → Foundation ─┬→ US1 ─┬→ US4 ─→ US6 ─┐
                    │       └→ US7 ─────────┤
                    ├→ US2 ───────→ US6 ────┤
                    ├→ US3 ───────→ US4 ────┤
                    ├→ US5 ───────→ US8 ────┤
                    └→ US8 ─────────────────┤
                                             └→ US9 → Polish
```

US5 is continuous: gate code can land early, while final CI evidence waits for all selected
stories. US8 and the first US5 architecture checker must coordinate changes to
`scripts/check_architecture.py`.

### Within each story

1. Add behavior/contract tests and confirm they fail for the missing behavior.
2. Implement contracts/value objects before use cases.
3. Implement persistence/adapters before wiring routes/workers.
4. Complete integration/failure tests and story evidence.
5. Do not begin a dependent story until the producer checkpoint passes.

---

## Parallel Opportunities by User Story

- **US1**: T023, T024 and T025 can be authored together; after T026, work on T027/T028 can
  proceed in separate `scripts/dev.py` functions with coordinated merge.
- **US2**: T032–T034 run in parallel; T035 and T037 run in parallel before T036/T039 wiring.
- **US3**: T041–T043 run in parallel before the safe runner and compatibility implementation.
- **US4**: T049–T055 are parallel test streams; T056 can proceed alongside repository T057,
  then T058–T062 follow their explicit contract/persistence dependencies.
- **US5**: T065–T067 run in parallel; T068 and T069 change separate scripts; workflow T073
  follows the stable commands.
- **US6**: T075–T079 run in parallel; T080 and T082 change separate access/audit components.
- **US7**: T087–T089 run in parallel; implementation converges in settings/dev orchestration.
- **US8**: T093–T095 run in parallel; documentation T098 can proceed after rule names stabilize.
- **US9**: T100/T101, T104/T105 and platform walkthroughs T107/T108 are parallel pairs.

Tasks marked `[P]` are file-independent at the point they appear. Parallel work that touches
`scripts/dev.py`, `bootstrap.py` or the same route must be serialized or merged only after
the prerequisite implementation is stable.

---

## Implementation Strategy

### MVP first

1. Complete Phase 1 and Phase 2.
2. Complete US1 through T031.
3. Stop and validate clean bootstrap/restart independently.

This MVP proves a reproducible core environment. It is not the complete F000 because health
failure semantics, migration safety, smoke reliability, gates, security/isolation, boundaries
and verified documentation remain.

### Incremental delivery

1. **Environment MVP**: Setup + Foundation + US1.
2. **Operational readiness**: US2 + US3.
3. **Async vertical slice**: US4.
4. **Automated governance**: US5 + US6 + US7.
5. **Maintainability and handoff**: US8 + US9.
6. **Release evidence**: Phase 12.

At every checkpoint, rerun already-complete story suites so a later story cannot silently
weaken bootstrap, migration, error, security or idempotency behavior.

### Scope guard

- Implement only paths named in this task list and artifacts required by F000.
- Do not create production Layer 1–5 modules as placeholders.
- Do not add Airbyte, OpenMetadata, MinIO, Neo4j, pgvector, MCP, LLM, Keycloak or Vault.
- Do not replace durable PostgreSQL state with Celery result state.
- Do not claim exactly-once delivery; verify one effective terminal result.
- Do not mark walkthrough/CI tasks complete without evidence from the named environment.

## Notes

- A checkbox may be marked complete only after its behavior/test and named artifact exist.
- Generated secret/evidence directories remain ignored; sanitized evidence intended for review
  may be copied to an approved tracked location during implementation.
- Commit after a logical task group; do not mix F001 or future-layer work into F000 commits.
- After task generation, run `$speckit-analyze` before `$speckit-implement` as required by
  the project constitution.
