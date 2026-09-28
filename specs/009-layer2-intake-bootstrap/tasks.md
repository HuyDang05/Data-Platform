# Tasks: F008 — Layer 2 Intake Bootstrap

**Input**: Design documents from `specs/009-layer2-intake-bootstrap/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`  
**Scope choice**: Intake F007 → Layer 2 (validate event/plan, idempotency, route
`STRUCTURED_EXTRACTION`, `ProcessingRun` `QUEUED`, GET status, E2E public event). Không
extraction, không HTTP loopback plan P1, không Kafka, không POST create-run, không runtime
library mới, không package extraction rỗng.

**Feature ID**: F008 (L2-M01). Thư mục spec: `009-layer2-intake-bootstrap`. Không thực thi
ProcessingPlan / SQL CRM. Additive Layer 1 chỉ: đọc plan đúng version + wire
`DispatchPublicationOutbox`.

**Tests**: Bắt buộc (spec DoD: unit/contract/integration/E2E/security/architecture/
migration). Trong mỗi user story, test đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì chạm file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có story label
- Mọi task có đường dẫn cụ thể

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Pin profile và gold intake fixtures; không thêm runtime library, không
`specify init`.

- [X] T001 [P] Ghi F008 profile IDs (run status `1.0`, intake task `1.0`, `intake-policy-f008-v1`, queue `layer2.intake.v1`, hash `sha256-jcs-f008-event-v1`, migration head `f008_0001`) trong `docs/version-matrix.md`
- [X] T002 [P] Tạo intake policy (VERIFIED-only, READY-only, POSTGRESQL TABLE/VIEW, `STRUCTURED_EXTRACTION`) trong `infra/fixtures/intake/intake-policy-f008-v1.json`
- [X] T003 [P] Tạo reader seed (`engineer-hr` + `layer2:run:read`) và gold expectations 22 fixture IDs trong `infra/fixtures/intake/readers-f008-v1.json` và `infra/fixtures/intake/gold-expectations.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Package Layer 2, schema `layer2_processing`, error/state/port/API shell,
architecture gate, additive L1 get-by-version, migrate/status matrix. Không extractor.

**Critical**: Hoàn tất phase này trước mọi user story.

- [X] T004 Viết migration tests (upgrade, repeat-upgrade, head `f008_0001`, không đụng `alembic_version_layer1` / `f007_0007`) trong `tests/integration/layer2/test_f008_migrations.py`
- [X] T005 [P] Viết compatibility tests khóa `/api/v1` sources, `/api/v2`–`/api/v7` và task v1–v3/v7 unchanged trong `tests/contract/test_f008_legacy_compatibility.py`
- [X] T006 [P] Viết contract artifact tests OpenAPI Layer 2, `layer1-asset-published.schema.json` khớp F007 `assetPublished`, `processing-plan-view.schema.json`, `layer2-intake-task.schema.json` (cấm `plan_fingerprint` trên event) trong `tests/contract/test_f008_contract_artifacts.py`
- [X] T007 [P] Cập nhật architecture tests: cho phép `src/data_platform/layer2`; vẫn cấm `layer3`–`layer5`; ARCH005 cấm Layer 2 import `layer1.domain`/`application`/`infrastructure` trong `tests/architecture/test_boundaries.py` và `tests/architecture/fixtures/layers/`
- [X] T008 Tạo `alembic-layer2.ini`, `migrations/layer2/env.py`, `migrations/layer2/script.py.mako` và revision `f008_0001_layer2_intake` (schema `layer2_processing`, version table `alembic_version_layer2`) trong `alembic-layer2.ini` và `migrations/layer2/`
- [X] T009 COPY `alembic-layer2.ini` vào image trong `Dockerfile`
- [X] T010 Thêm `migrate_layer2` + `migration_namespaces` (foundation `f000_0001`, layer1 `f007_0007`, layer2 `f008_0001`) không thay foundation heads trong `scripts/dev.py`, `src/data_platform/bootstrap.py` và `src/data_platform/foundation/contracts/health.py`
- [X] T011 Tạo package skeleton chỉ intake (`domain`, `application/ports`, `application/use_cases`, `contracts`, `infrastructure/db`, `infrastructure/layer1`, `infrastructure/messaging`, `api/v1`, `workers`) trong `src/data_platform/layer2/`
- [X] T012 Thêm error catalog Layer 2 (`L2_CONTRACT_INVALID` … `L2_INTERNAL_ERROR`) trong `src/data_platform/layer2/contracts/errors.py`
- [X] T013 Hiện thực run/inbox states (cấm `RUNNING` trong F008) trong `src/data_platform/layer2/domain/run_states.py`
- [X] T014 Định nghĩa ports `processing_plan_reader.py`, `intake_store.py`, `layer2_outbox.py` trong `src/data_platform/layer2/application/ports/`
- [X] T015 Tạo ORM mappings inbox/run/snapshot/step_run/outbox trong `src/data_platform/layer2/infrastructure/db/models.py` và `src/data_platform/layer2/infrastructure/db/base.py`
- [X] T016 Hiện thực repository stubs (upsert inbox, get run by tenant) trong `src/data_platform/layer2/infrastructure/db/repository.py`
- [X] T017 Tạo v1 contract primitives (`ProcessingRunStatus`, intake task) trong `src/data_platform/layer2/contracts/v1/common.py`, `src/data_platform/layer2/contracts/v1/run.py` và `src/data_platform/layer2/contracts/v1/__init__.py`
- [X] T018 Tạo `/api/v1/layer2` router shell, LocalBearer + `X-Actor-ID`, mount cạnh Layer 1 v1 trong `src/data_platform/layer2/api/v1/router.py`, `src/data_platform/layer2/api/v1/runs.py` và `src/data_platform/bootstrap.py`
- [X] T019 Thêm queue `layer2.intake.v1` và route task `data_platform.layer2.intake` trong `src/data_platform/foundation/infrastructure/queue/celery_app.py`
- [X] T020 Map `ProcessingPlanView` → Layer 2 plan document (không import Layer 1 domain) trong `src/data_platform/layer2/infrastructure/layer1/plan_mapper.py`
- [X] T021 Additive L1: `get_processing_plan(tenant_id, plan_id, version)` trong `src/data_platform/layer1/infrastructure/db/repository.py`, `src/data_platform/layer1/application/ports/catalog.py` và `src/data_platform/layer1/application/use_cases/get_processing_plan.py`
- [X] T022 Wire file policy + reader directory trong `src/data_platform/layer2/infrastructure/intake/file_policy.py` và `src/data_platform/bootstrap.py`
- [X] T023 Mở rộng `scripts/verify_contracts.py` để validate OpenAPI F008 + event/plan-view/task; regression F007/v1–v7

**Checkpoint**: Layer 2 schema/package/API shell/architecture xanh; F000–F007 HTTP không regress; migrate báo đủ ba namespace.

---

## Phase 3: User Story 1 — Tiếp nhận handoff hợp lệ từ F007 (Priority: P1) 🎯 MVP

**Goal**: Event `1.0` + plan `READY`/`VERIFIED`/`STRUCTURED_EXTRACTION` → một run `QUEUED` + snapshot; giữ `correlation_id`; 0 source adapter.

**Independent Test**: Fixture `valid-sql-ready`; intake use case/worker tạo đúng một run `QUEUED` và một snapshot; 0 extractor.

- [X] T024 [P] [US1] Viết domain tests reconcile identity + route SQL TABLE/VIEW trong `tests/unit/layer2/test_f008_routing.py` và `tests/unit/layer2/test_f008_reconciliation.py`
- [X] T025 [P] [US1] Viết event hash tests `sha256-jcs-f008-event-v1` trong `tests/unit/layer2/test_f008_event_hash.py`
- [X] T026 [P] [US1] Viết contract tests intake task envelope trong `tests/contract/test_f008_intake_task.py`
- [X] T027 [US1] Viết integration `valid-sql-ready` (plan reader fake, 0 connector) trong `tests/integration/layer2/test_f008_valid_intake.py`
- [X] T028 [US1] Hiện thực domain inbox/run/snapshot/route trong `src/data_platform/layer2/domain/inbox.py`, `src/data_platform/layer2/domain/processing_run.py`, `src/data_platform/layer2/domain/workflow_snapshot.py` và `src/data_platform/layer2/domain/routing.py`
- [X] T029 [US1] Hiện thực `ingest_published_asset` (txn A inbox → đọc plan ngoài txn → txn B run/snapshot/outbox `QUEUED`) trong `src/data_platform/layer2/application/use_cases/ingest_published_asset.py`
- [X] T030 [US1] Hiện thực worker `intake_published_asset` trong `src/data_platform/layer2/workers/intake_task.py` và đăng ký Celery trong `src/data_platform/bootstrap.py`
- [X] T031 [US1] Bootstrap `ProcessingPlanReader`: callable `GetProcessingPlan` + `processing_plan_view` + `plan_mapper` (không HTTP loopback) trong `src/data_platform/bootstrap.py` và `src/data_platform/layer2/infrastructure/layer1/plan_reader.py`
- [X] T032 [US1] Persist unique inbox `(tenant_id, event_id)` và run semantic key trong `src/data_platform/layer2/infrastructure/db/repository.py`
- [X] T033 [US1] Viết E2E AC-001 `valid-sql-ready` trong `tests/e2e/test_f008_valid_intake.py`

**Checkpoint**: Demo intake SQL VERIFIED → `QUEUED`; 0 CRM/extractor.

---

## Phase 4: User Story 2 — Redelivery không tạo kết quả trùng (Priority: P1)

**Goal**: Sequential, concurrent, semantic duplicate, tamper hash, crash-after-commit → một effective run/snapshot/outbox command.

**Independent Test**: Cùng event hai lần; concurrent; hai `event_id` cùng plan version; payload hash khác → `L2_IDEMPOTENCY_CONFLICT`.

- [X] T034 [P] [US2] Viết unit tests delivery/semantic/tamper hash trong `tests/unit/layer2/test_f008_idempotency.py`
- [X] T035 [US2] Viết integration sequential + concurrent unique conflict trong `tests/integration/layer2/test_f008_idempotency.py`
- [X] T036 [US2] Viết integration crash-after-commit-before-ack trong `tests/integration/layer2/test_f008_redelivery_after_commit.py`
- [X] T037 [US2] Enforce unique constraints + DEDUPLICATED path trong `src/data_platform/layer2/infrastructure/db/repository.py` và `src/data_platform/layer2/application/use_cases/ingest_published_asset.py`
- [X] T038 [US2] Unique Layer 2 outbox command `(tenant_id, run_id, command_type)` trong `src/data_platform/layer2/domain/outbox.py` và `src/data_platform/layer2/infrastructure/db/models.py`
- [X] T039 [US2] Security audit `L2_IDEMPOTENCY_CONFLICT` trong `src/data_platform/layer2/application/use_cases/ingest_published_asset.py`
- [X] T040 [US2] Viết E2E AC-002/AC-004/AC-005 trong `tests/e2e/test_f008_idempotency.py`

**Checkpoint**: Exactly-once-effective trên run, snapshot, logical outbox.

---

## Phase 5: User Story 3 — Fail closed với handoff không hợp lệ (Priority: P1)

**Goal**: Mismatch/version/status/trust/processor/extra field/secret canary bị chặn trước source access; unsupported processor không malformed.

**Independent Test**: Fixtures mismatch 6–17 + `secret-canary`; 0 connector.

- [ ] T041 [P] [US3] Viết unit tests error mapping (schema, tenant, asset, plan version, catalog FQN, trust, plan status, fingerprint) trong `tests/unit/layer2/test_f008_fail_closed.py`
- [ ] T042 [P] [US3] Viết unit tests `L2_PROCESSOR_UNSUPPORTED` vs malformed trong `tests/unit/layer2/test_f008_unsupported_processor.py`
- [ ] T043 [P] [US3] Viết security tests secret canary (event/plan/log/API) trong `tests/security/test_f008_secret_canary.py`
- [ ] T044 [US3] Viết integration fail-closed fixtures trong `tests/integration/layer2/test_f008_fail_closed.py`
- [ ] T045 [US3] Hiện thực strict event validation (extra properties, timezone, producer) trong `src/data_platform/layer2/domain/event_contract.py`
- [ ] T046 [US3] Hiện thực forbidden-key recursion trong `src/data_platform/layer2/domain/safety.py`
- [ ] T047 [US3] Map error codes + `BLOCKED`/`REJECTED` không queue trong `src/data_platform/layer2/application/use_cases/ingest_published_asset.py`
- [ ] T048 [US3] Viết E2E fail-closed sample (tenant mismatch + unsupported processor) trong `tests/e2e/test_f008_fail_closed.py`

**Checkpoint**: 100% policy/contract fixtures chặn trước source; AC-006–010, AC-014.

---

## Phase 6: User Story 4 — Phục hồi khi đọc plan lỗi tạm thời (Priority: P1)

**Goal**: Timeout/503 → `L2_PLAN_READ_UNAVAILABLE` retry hữu hạn; 401/403/404/contract → không retry mù; phục hồi chỉ một run.

**Independent Test**: `plan-read-transient`, `plan-not-found`.

- [ ] T049 [P] [US4] Viết unit tests classify transient vs permanent plan-read trong `tests/unit/layer2/test_f008_plan_read_errors.py`
- [ ] T050 [US4] Viết integration first-read 503 then success → một run trong `tests/integration/layer2/test_f008_plan_read_retry.py`
- [ ] T051 [US4] Viết integration 404/`L2_PLAN_NOT_FOUND` no blind retry trong `tests/integration/layer2/test_f008_plan_not_found.py`
- [ ] T052 [US4] Classify reader errors + attempt_count trong `src/data_platform/layer2/infrastructure/layer1/plan_reader.py` và `src/data_platform/layer2/workers/intake_task.py`
- [ ] T053 [US4] Worker retry chỉ transient; exhaustion dead-letter/FAILED trong `src/data_platform/layer2/workers/intake_task.py`
- [ ] T054 [US4] Viết E2E AC-011/AC-012 trong `tests/e2e/test_f008_plan_read.py`

**Checkpoint**: Retry hữu hạn; không duplicate run; permanent errors redact.

---

## Phase 7: User Story 5 — Xem trạng thái run an toàn (Priority: P1)

**Goal**: GET `/api/v1/layer2/runs/{run_id}` tenant-scoped; 404 conceal; redact; giữ `correlation_id`.

**Independent Test**: Tenant đúng 200; tenant khác 404; response không secret/raw event.

- [ ] T055 [P] [US5] Viết contract tests GET 200/404 envelope trong `tests/contract/test_f008_run_status_api.py`
- [ ] T056 [US5] Viết integration cross-tenant concealment trong `tests/integration/layer2/test_f008_run_status.py`
- [ ] T057 [US5] Hiện thực `get_run` (tenant filter, 404 conceal) trong `src/data_platform/layer2/application/use_cases/get_run.py`
- [ ] T058 [US5] Wire GET + scope `layer2:run:read` trong `src/data_platform/layer2/api/v1/runs.py` và `src/data_platform/bootstrap.py`
- [ ] T059 [US5] Đảm bảo status DTO không gồm raw payload/`secret_ref` trong `src/data_platform/layer2/contracts/v1/run.py`
- [ ] T060 [US5] Viết E2E AC-013 `cross-tenant-status` trong `tests/e2e/test_f008_run_status.py`

**Checkpoint**: Data Engineer xem được QUEUED/BLOCKED; conceal cross-tenant.

---

## Phase 8: User Story 6 — Cầu nối F007 đến F008 end-to-end (Priority: P1)

**Goal**: Outbox F007 `layer1.asset.published` → Celery → intake `QUEUED`; 0 import nội bộ xuyên layer; snapshot immutable AC-017.

**Independent Test**: `f007-demo --fixture A` rồi consumer public boundary; cùng `correlation_id`.

- [ ] T061 [P] [US6] Viết architecture tests Layer 1 không import `data_platform.layer2`; Layer 2 không import Layer 1 non-contracts trong `tests/architecture/test_f008_cross_layer.py`
- [ ] T062 [P] [US6] Viết unit tests snapshot immutable sau `PLANNED` trong `tests/unit/layer2/test_f008_snapshot_immutability.py`
- [ ] T063 [US6] Wire `DispatchPublicationOutbox` sau `ExecutePublication` SUCCEEDED trong `src/data_platform/layer1/workers/catalog_publish_task.py`
- [ ] T064 [US6] Celery `PublicationOutboxSink` chỉ `layer1.asset.published` → task intake (không import Layer 2 từ `layer1`) trong `src/data_platform/foundation/infrastructure/queue/published_asset_sink.py` và `src/data_platform/bootstrap.py`
- [ ] T065 [US6] Viết integration dispatcher → fake broker → ingest trong `tests/integration/layer2/test_f008_handoff_bridge.py`
- [ ] T066 [US6] Chặn snapshot UPDATE sau `PLANNED` trong `src/data_platform/layer2/infrastructure/db/repository.py` và `src/data_platform/layer2/domain/workflow_snapshot.py`
- [ ] T067 [US6] Viết E2E AC-015 F007 gold SQL → F008 `QUEUED` trong `tests/e2e/test_f008_f007_handoff.py`

**Checkpoint**: Handoff public boundary hoàn tất; demo không chỉ gọi use case Layer 2.

---

## Phase 9: Polish & Cross-Cutting Validation

**Purpose**: Demo commands, docs, gates. Không LangGraph/Polars/OCR, không POST runs.

- [ ] T068 [P] Invariants: 0 extractor/source adapter; correlation xuyên; metrics intake tối thiểu trong `tests/security/test_f008_core_invariants.py`
- [ ] T069 Thêm `f008-fixtures verify` và `f008-demo` (`valid-sql-ready`, `e2e-from-f007`) trong `scripts/dev.py` theo `specs/009-layer2-intake-bootstrap/quickstart.md`
- [ ] T070 [P] Cập nhật README Layer 2 intake (không extraction) trong `README.md`
- [ ] T071 [P] Cập nhật runbook migrate ba namespace trong `docs/runbooks/local-development.md`
- [ ] T072 Chạy format/lint/type/unit/contract/integration/security/architecture/E2E tới khi gates xanh trong `src/`, `tests/` và `scripts/`
- [ ] T073 Chạy quickstart F008 và ghi `artifacts/f008/acceptance-report.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T001–T003 song song.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1; chặn mọi user story.
- **US1 Valid intake**: Phụ thuộc Foundational; MVP.
- **US2 Idempotency**: Cần US1 persist path.
- **US3 Fail closed**: Có thể song song với US2 sau US1 domain ingest.
- **US4 Plan-read retry**: Cần US1 reader + worker.
- **US5 Status API**: Cần US1 run rows.
- **US6 E2E bridge**: Cần US1 worker + F007 dispatcher wire.
- **Phase 9 — Polish**: Sau P1 US1–US6.

### User Story Dependency Graph

```text
Setup → Foundational → US1 (valid QUEUED)
                         ├→ US2 (idempotency / conflict)
                         ├→ US3 (fail closed)
                         ├→ US4 (plan read retry)
                         ├→ US5 (GET status)
                         └→ US6 (F007 outbox → Celery → intake)
                                ↓
                             Polish
```

### Within Each User Story

1. Viết tests, xác nhận fail.
2. Domain rules trước use case.
3. Use case trước API/worker.
4. Independent story test trước checkpoint.

---

## Parallel Opportunities by Story

### Setup

```text
T001 version-matrix || T002 intake-policy || T003 readers/gold
```

### Foundational

```text
T005 legacy compatibility || T006 contract artifacts || T007 architecture fixtures
```

### US1

```text
T024 routing tests || T025 event hash tests || T026 intake task contract
```

### US3

```text
T041 fail-closed unit || T042 unsupported processor || T043 secret canary
```

### US6

```text
T061 cross-layer architecture || T062 snapshot immutability unit
```

### Polish

```text
T068 invariants || T070 README || T071 runbook
```

---

## Implementation Strategy

### Fastest Demonstrable Product (MVP)

1. Setup + Foundational.
2. US1 — `valid-sql-ready` → run `QUEUED`.
3. **STOP AND VALIDATE**: một snapshot, `correlation_id`, 0 extractor.
4. US6 — wire outbox → Celery (handoff thật).
5. US2 — redelivery.

### P1 Completion

1. US3 fail closed.
2. US4 plan-read retry.
3. US5 GET status + conceal.

### Scope Guardrails

- Không PostgreSQL CRM query, Polars, Pandera, OCR, LangGraph, LLM, MCP invoke.
- Không thêm field event v1.0 (`plan_fingerprint`).
- Không HTTP loopback plan P1.
- Không POST `/api/v1/layer2/runs`.
- Không Kafka / service mới.
- Không package `layer2` extraction/cleaning/enrichment rỗng.
- Không đổi contract JSON F007 producer trừ additive get-by-version.
- Fake plan reader trong unit/integration; E2E US6 bắt buộc public event boundary.
