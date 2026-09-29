# Tasks: F009 — PostgreSQL Extraction Normalization and Quality

**Input**: Design documents from `specs/010-postgresql-extraction-quality/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`  
**Scope choice**: Dispatch F008 outbox → controlled PostgreSQL read `public.customer` →
keyset batch/checkpoint → deterministic normalize → quality/quarantine → staged
artifacts → `READY_FOR_ENTITY_RESOLUTION`. Không run `SUCCEEDED`, không entity
resolution/Layer 3, không Kafka, không Polars/Pandera, không sửa `f008_0001`, không
đọc credential Layer 1.

**Feature ID**: F009 (L2-M02 + normalization/quality P1). Thư mục spec:
`010-postgresql-extraction-quality`. Tái sử dụng `ProcessingRun`/`WorkflowSnapshot`/
`StepRun`/`enqueue_structured_extraction` F008.

**Tests**: Bắt buộc (spec DoD: unit/contract/integration/E2E/security/architecture/
migration/data-quality). Trong mỗi user story, test đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì chạm file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có story label
- Mọi task có đường dẫn cụ thể

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Pin profile F009 và gold structured fixtures; 0 runtime library mới; không
sửa im lặng `infra/fixtures/intake/`.

- [X] T001 [P] Ghi F009 profile IDs (HTTP status `1.0` additive, structured task `1.0`, completed event `1.0`, queue `layer2.structured.v1`, profile `extraction-profile-f009-v1`, ruleset `customer-normalize-f009-v1`, quality `quality-policy-f009-v1`, migration head `f009_0002`) trong `docs/version-matrix.md`
- [X] T002 [P] Tạo extraction profile gold (`public.customer`, projection năm cột, cursor `id`, `batch_size=3`) trong `infra/fixtures/structured/extraction-profile-f009-v1.json`
- [X] T003 [P] Tạo quality policy (quarantine ratio `0.20`, min accepted `1`) trong `infra/fixtures/structured/quality-policy-f009-v1.json`
- [X] T004 [P] Tạo source bindings (không password; `binding_id` + allowlist) trong `infra/fixtures/structured/source-bindings-f009-v1.json`
- [X] T005 [P] Tạo gold expectations 27 fixture IDs trong `infra/fixtures/structured/gold-expectations.json`
- [X] T006 [P] Tạo SQL additive `CREATE ROLE layer2_customer_reader` + `GRANT SELECT` chỉ `public.customer` trong `infra/fixtures/crm/f009-layer2-reader.sql`
- [X] T007 [P] Tạo seed 10 customer gold rows (whitespace/NFC/email/phone/quarantine/future) trong `infra/fixtures/structured/gold-customers-f009-v1.sql`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Migration `f009_0002`, mở state machine, error catalog, ports, queue,
contract wiring. Không đọc CRM, không dispatch extractor cho đến user stories.

**Critical**: Hoàn tất phase này trước mọi user story.

- [X] T008 Viết migration tests (upgrade từ `f008_0001`, repeat-upgrade, head `f009_0002`, F008 `QUEUED` rows còn hợp lệ, downgrade fail khi còn artifact) trong `tests/integration/layer2/test_f009_migrations.py`
- [X] T009 [P] Viết contract artifact tests OpenAPI additive, `layer2-structured-processing-task.schema.json`, manifest/completed/quality/normalized schemas (`additionalProperties: false`) trong `tests/contract/test_f009_contract_artifacts.py`
- [X] T010 [P] Viết compatibility tests khóa F008 intake task, `/api/v1` sources, `/api/v7`, không `/api/v9` trong `tests/contract/test_f009_legacy_compatibility.py`
- [X] T011 [P] Viết architecture tests: Layer 2 postgres/staging không import `layer1.domain`/`infrastructure`; cấm `layer3` trong `tests/architecture/test_f009_boundaries.py` và `tests/architecture/fixtures/layers/`
- [X] T012 Tạo revision `f009_0002_structured_processing` (`down_revision = f008_0001`; drop `ck_processing_runs_no_running`; mở CHECK run/step; bảng attempt/checkpoint/access/artifact/quality/outbox_events) trong `migrations/layer2/versions/f009_0002_structured_processing.py`
- [X] T013 Mở `ProcessingRunStatus`/`StepRunStatus`/phase enums F009 (cho phép `RUNNING`; cấm run `SUCCEEDED`) trong `src/data_platform/layer2/domain/run_states.py`
- [X] T014 Thêm error catalog F009 (`L2_EXTRACTION_COMMAND_INVALID` … `L2_STRUCTURED_TASK_CONFLICT`) trong `src/data_platform/layer2/contracts/errors.py`
- [X] T015 Mở ORM mappings run/step/outbox + bảng F009 trong `src/data_platform/layer2/infrastructure/db/models.py`
- [X] T016 Mở repository stubs (claim outbox, load run/snapshot/step, optimistic version) trong `src/data_platform/layer2/infrastructure/db/repository.py`
- [X] T017 Định nghĩa ports `controlled_data_access.py`, `artifact_staging.py`, `structured_store.py` trong `src/data_platform/layer2/application/ports/`
- [X] T018 Thêm queue `layer2.structured.v1` và routes `data_platform.layer2.structured_processing` / `data_platform.layer2.dispatch_outbox` trong `src/data_platform/foundation/infrastructure/queue/celery_app.py`
- [X] T019 Thêm settings binding Layer 2 (`DATA_PLATFORM_LAYER2_SOURCE_PASSWORD_FILE`, không reuse CRM discovery password) trong `src/data_platform/foundation/infrastructure/configuration/settings.py`
- [X] T020 Mở `scripts/verify_contracts.py` validate contracts F009 + OpenAPI `quality-report`
- [X] T021 Tạo Pydantic `Layer2StructuredProcessingTaskV1` trong `src/data_platform/layer2/contracts/v1/structured_task.py`
- [X] T022 Mở optional status fields (phase, counts, disposition, refs) trên DTO trong `src/data_platform/layer2/contracts/v1/run.py`
- [X] T023 Cập nhật `scripts/dev.py` `migration_namespaces` head Layer 2 `f009_0002` (không đụng foundation heads) trong `scripts/dev.py` và `src/data_platform/foundation/contracts/health.py`

**Checkpoint**: Migrate `f009_0002`; F008 intake vẫn `QUEUED`; architecture/contract xanh; 0 CRM query.

---

## Phase 3: User Story 1 — Dispatch queued structured-processing command (Priority: P1) 🎯 MVP

**Goal**: Command `PENDING` được claim/publish một lần có hiệu lực; task chỉ reference; crash-after-publish không tạo hai effective executions.

**Independent Test**: Fixture pending F008 → `SENT`; duplicate dispatcher/`outbox-crash-after-publish`/`duplicate-structured-task`.

- [X] T024 [P] [US1] Viết contract tests structured task (cấm SQL/credential/records/plan body) trong `tests/contract/test_f009_structured_task.py`
- [X] T025 [P] [US1] Viết unit tests claim → SENT / FAILED / DEAD_LETTER trong `tests/unit/layer2/test_f009_outbox_dispatch.py`
- [X] T026 [US1] Viết integration `PENDING` claim + fake broker trong `tests/integration/layer2/test_f009_dispatch.py`
- [X] T027 [US1] Viết integration crash-after-publish idempotent trong `tests/integration/layer2/test_f009_dispatch_redelivery.py`
- [X] T028 [US1] Hiện thực transition outbox Layer 2 trong `src/data_platform/layer2/domain/outbox.py`
- [X] T029 [US1] Hiện thực `dispatch_layer2_outbox` trong `src/data_platform/layer2/application/use_cases/dispatch_layer2_outbox.py`
- [X] T030 [US1] Hiện thực worker `dispatch_outbox_task.py` trong `src/data_platform/layer2/workers/dispatch_outbox_task.py`
- [X] T031 [US1] Gọi dispatcher sau ingest thành công (không đưa CRM vào `IngestPublishedAsset`) trong `src/data_platform/layer2/workers/intake_task.py` và `src/data_platform/bootstrap.py`
- [X] T032 [US1] Persist claim/`available_at`/attempt trên `outbox_commands` trong `src/data_platform/layer2/infrastructure/db/repository.py`
- [X] T033 [US1] Viết E2E AC-001/AC-002 trong `tests/e2e/test_f009_dispatch.py`

**Checkpoint**: Pending F008 → Celery structured task reference-only; intake use case vẫn 0 extractor.

---

## Phase 4: User Story 2 — Controlled PostgreSQL batch extraction (Priority: P1)

**Goal**: Preflight + read-only `public.customer`; keyset 4 batches cho 10 rows; không `SELECT *`/`audit_log`/DML; schema drift/`BLOCKED` khi thiếu profile.

**Independent Test**: `valid-customer-batches`, `denied-audit-log`, `projection-minimization`, `required-column-missing`, `optional-column-added`.

- [ ] T034 [P] [US2] Viết unit tests preflight (profile, cursor, allowlist, snapshot fingerprint) trong `tests/unit/layer2/test_f009_preflight.py`
- [ ] T035 [P] [US2] Viết unit tests query safety (không `SELECT *`, identifier quote, không SQL từ `raw_reference`) trong `tests/unit/layer2/test_f009_query_safety.py`
- [ ] T036 [US2] Viết integration keyset 10 rows / batch 3 / 4 batches trong `tests/integration/layer2/test_f009_keyset_extract.py`
- [ ] T037 [US2] Viết integration `denied-audit-log` + `L2_SOURCE_NOT_ALLOWED` trước query trong `tests/integration/layer2/test_f009_denied_object.py`
- [ ] T038 [US2] Viết integration schema drift / optional column ignored trong `tests/integration/layer2/test_f009_schema_drift.py`
- [ ] T039 [US2] Load profile + binding files trong `src/data_platform/layer2/infrastructure/intake/extraction_profile.py` và `src/data_platform/layer2/infrastructure/postgres/bindings.py`
- [ ] T040 [US2] Hiện thực adapter `ControlledDataAccessPort` (READ ONLY, REPEATABLE READ, GRANT-limited role) trong `src/data_platform/layer2/infrastructure/postgres/controlled_access.py`
- [ ] T041 [US2] Hiện thực preflight + extract batches (chưa normalize) trong `src/data_platform/layer2/application/use_cases/process_structured_run.py`
- [ ] T042 [US2] Ghi `access_attempts` + `extracted_batch_manifests` (không JSONB full rows) trong `src/data_platform/layer2/infrastructure/db/repository.py`
- [ ] T043 [US2] Worker `structured_processing_task.py` load DB state (không tin payload) trong `src/data_platform/layer2/workers/structured_processing_task.py` và `src/data_platform/bootstrap.py`
- [ ] T044 [US2] Viết E2E AC-003–007, AC-011–012 (extract-only assertions) trong `tests/e2e/test_f009_extract.py`

**Checkpoint**: Gold CRM đọc 4 batches; 0 mutation; 0 `audit_log`; binding Layer 2.

---

## Phase 5: User Story 3 — Resume từ checkpoint (Priority: P1)

**Goal**: Checkpoint sau mỗi batch; crash sau batch 2 resume; redelivery sau complete không query lại; orphan artifact reconcile; staging transient retry.

**Independent Test**: `worker-crash-after-batch-2`, `redelivery-after-completion`, `artifact-write-transient`.

- [ ] T045 [P] [US3] Viết unit tests checkpoint invalid profile/snapshot trong `tests/unit/layer2/test_f009_checkpoint.py`
- [ ] T046 [US3] Viết integration crash-after-batch-2 resume trong `tests/integration/layer2/test_f009_resume.py`
- [ ] T047 [US3] Viết integration redelivery-after-completion skip source trong `tests/integration/layer2/test_f009_redelivery_complete.py`
- [ ] T048 [US3] Viết integration artifact write transient + checksum mismatch trong `tests/integration/layer2/test_f009_staging_retry.py`
- [ ] T049 [US3] Hiện thực `ArtifactStagingPort` fake + S3/MinIO adapter trong `src/data_platform/layer2/infrastructure/staging/memory.py` và `src/data_platform/layer2/infrastructure/staging/s3.py`
- [ ] T050 [US3] Persist `batch_checkpoints` + `step_attempts` + orphan reconcile trong `src/data_platform/layer2/domain/checkpoint.py` và `src/data_platform/layer2/infrastructure/db/repository.py`
- [ ] T051 [US3] Nhúng checkpoint/resume vào `process_structured_run.py` trong `src/data_platform/layer2/application/use_cases/process_structured_run.py`
- [ ] T052 [US3] Viết E2E AC-008/AC-009/AC-019 trong `tests/e2e/test_f009_checkpoint.py`

**Checkpoint**: Resume không duplicate batch; complete redelivery 0 query nguồn.

---

## Phase 6: User Story 4 — Deterministic customer normalization (Priority: P1)

**Goal**: Ruleset versioned; NFC/trim name; email/phone/birth value states; cùng input → cùng checksum; không merge entity.

**Independent Test**: `normalization-unicode-whitespace`, `email-null-invalid`, `phone-region-known-unknown`; normalize hai lần cùng fingerprint.

- [ ] T053 [P] [US4] Viết unit tests name/email/phone/date/id rules trong `tests/unit/layer2/test_f009_normalization.py`
- [ ] T054 [P] [US4] Viết contract tests `NormalizedCustomerRecordV1` trong `tests/contract/test_f009_normalized_record.py`
- [ ] T055 [US4] Viết integration deterministic checksum replay trong `tests/integration/layer2/test_f009_normalize_replay.py`
- [ ] T056 [US4] Hiện thực ruleset `customer-normalize-f009-v1` trong `src/data_platform/layer2/domain/normalization.py`
- [ ] T057 [US4] Ghi normalized NDJSON qua staging (không operational row payload) trong `src/data_platform/layer2/application/use_cases/process_structured_run.py`
- [ ] T058 [US4] Field provenance (path, hash/ref, rule version) trong `src/data_platform/layer2/domain/provenance.py`
- [ ] T059 [US4] Viết E2E AC-013–015 trong `tests/e2e/test_f009_normalization.py`

**Checkpoint**: Gold name/email/phone states đúng; checksum ổn định.

---

## Phase 7: User Story 5 — Quality validation and quarantine (Priority: P1)

**Goal**: Record disposition + dataset `PASS_WITH_WARNINGS` / `FAIL`; threshold từ policy file; `FAIL` không completed event.

**Independent Test**: `invalid-required-name`, `quality-pass-with-warnings`, `quality-threshold-fail`.

- [ ] T060 [P] [US5] Viết unit tests quality rules + quarantine ratio trong `tests/unit/layer2/test_f009_quality.py`
- [ ] T061 [P] [US5] Viết contract tests quality report + completed event (FAIL không PASS enum trên completed) trong `tests/contract/test_f009_quality_event.py`
- [ ] T062 [US5] Viết integration gold PASS_WITH_WARNINGS vs threshold FAIL trong `tests/integration/layer2/test_f009_quality_gates.py`
- [ ] T063 [US5] Hiện thực quality engine đọc `quality-policy-f009-v1.json` trong `src/data_platform/layer2/domain/quality.py`
- [ ] T064 [US5] Persist `quality_reports` summary + quarantine artifact trong `src/data_platform/layer2/infrastructure/db/repository.py`
- [ ] T065 [US5] Finalize step `SUCCEEDED_WITH_WARNINGS` / run `READY_FOR_ENTITY_RESOLUTION` hoặc block `L2_QUALITY_GATE_FAILED` trong `src/data_platform/layer2/application/use_cases/process_structured_run.py`
- [ ] T066 [US5] Persist `outbox_events` completed chỉ khi PASS/PASS_WITH_WARNINGS trong `src/data_platform/layer2/domain/completion_event.py` và `src/data_platform/layer2/infrastructure/db/repository.py`
- [ ] T067 [US5] Viết E2E AC-016/AC-017/AC-020 trong `tests/e2e/test_f009_quality.py`

**Checkpoint**: Gold 9 kept + 1 quarantine; failure fixture không `READY_FOR_ENTITY_RESOLUTION`.

---

## Phase 8: User Story 6 — Inspect processing result (Priority: P1)

**Goal**: GET status additive + GET quality-report; 404 conceal; 0 PII/credential.

**Independent Test**: Tenant đúng xem progress/quality; `cross-tenant-quality-status`; `secret-canary`; không raw rows trong `layer2_processing`.

- [ ] T068 [P] [US6] Viết contract tests GET status optional fields + quality-report summary trong `tests/contract/test_f009_run_status_api.py`
- [ ] T069 [US6] Viết integration cross-tenant 404 quality + status trong `tests/integration/layer2/test_f009_status_tenant.py`
- [ ] T070 [US6] Viết security secret canary (task/DB/log/API/artifact metadata) trong `tests/security/test_f009_secret_canary.py`
- [ ] T071 [US6] Mở `get_run` trả field F009 trong `src/data_platform/layer2/application/use_cases/get_run.py`
- [ ] T072 [US6] Hiện thực `get_quality_report` trong `src/data_platform/layer2/application/use_cases/get_quality_report.py`
- [ ] T073 [US6] Wire GET `/runs/{run_id}/quality-report` trong `src/data_platform/layer2/api/v1/runs.py` và `src/data_platform/layer2/api/v1/router.py`
- [ ] T074 [US6] Viết E2E AC-021–023 trong `tests/e2e/test_f009_status.py`

**Checkpoint**: Data Engineer thấy phase/counts/refs; auditor không thấy raw customer trên API.

---

## Phase 9: User Story 7 — End-to-end F007 to F009 (Priority: P1)

**Goal**: Một run từ publication → QUEUED → structured result; manifest checksum khớp artifact; 0 cross-layer internal import; `correlation_id` xuyên suốt.

**Independent Test**: `f007-f008-f009-e2e`; AC-018/AC-024.

- [ ] T075 [P] [US7] Viết architecture tests F009 adapters không import Layer 1 internals trong `tests/architecture/test_f009_cross_layer.py`
- [ ] T076 [US7] Viết integration manifest checksum khớp object store trong `tests/integration/layer2/test_f009_artifact_integrity.py`
- [ ] T077 [US7] Ghi `StructuredProcessingManifestV1` + snapshot marker trong `src/data_platform/layer2/application/use_cases/process_structured_run.py`
- [ ] T078 [US7] Metrics/log correlation (không PII/SQL values) trong `src/data_platform/layer2/application/structured_metrics.py`
- [ ] T079 [US7] Viết E2E AC-010/AC-018/AC-024 `f007-f008-f009-e2e` trong `tests/e2e/test_f009_f007_handoff.py`

**Checkpoint**: Vertical slice demo: F007 A → F008 QUEUED → F009 `READY_FOR_ENTITY_RESOLUTION`.

---

## Phase 10: Polish & Cross-Cutting Validation

**Purpose**: Demo commands, docs, gates. Không Polars/LLM/POST create-run.

- [ ] T080 [P] Invariants: 0 run `SUCCEEDED`; 0 raw rows operational JSONB; 0 Layer 1 credential read trong `tests/security/test_f009_core_invariants.py`
- [ ] T081 Thêm `f009-fixtures verify` và `f009-demo` (`valid-customer-batches`, `e2e-from-f007`) trong `scripts/dev.py` theo `specs/010-postgresql-extraction-quality/quickstart.md`
- [ ] T082 [P] Cập nhật README F009 (không extraction Layer 3) trong `README.md`
- [ ] T083 [P] Cập nhật runbook binding Layer 2 / MinIO staging / migrate `f009_0002` trong `docs/runbooks/local-development.md`
- [ ] T084 Apply GRANT `layer2_customer_reader` vào bootstrap CRM khi cần trong `scripts/dev.py` và `infra/fixtures/crm/f009-layer2-reader.sql`
- [ ] T085 Chạy format/lint/type/unit/contract/integration/security/architecture/E2E tới khi gates xanh trong `src/`, `tests/` và `scripts/`
- [ ] T086 Chạy quickstart F009 và ghi `artifacts/f009/acceptance-report.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T001–T007 song song.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1; chặn mọi user story.
- **US1 Dispatch**: Phụ thuộc Foundational; MVP.
- **US2 Extract**: Cần US1 task delivery (hoặc gọi use case với command CLAIMED trong test).
- **US3 Checkpoint**: Cần US2 batch write path.
- **US4 Normalize**: Cần extracted artifact (US2); có thể fake NDJSON trong unit.
- **US5 Quality**: Cần US4 normalized records.
- **US6 Status API**: Cần US5 disposition trên run (hoặc seed DB).
- **US7 E2E**: Cần US1–US6 trên happy path.
- **Phase 10 — Polish**: Sau P1 US1–US7.

### User Story Dependency Graph

```text
Setup → Foundational → US1 (dispatch SENT)
                         └→ US2 (controlled extract)
                              └→ US3 (checkpoint/resume)
                                   └→ US4 (normalize)
                                        └→ US5 (quality + completed event)
                                             ├→ US6 (GET status/quality)
                                             └→ US7 (F007→F009 E2E)
                                                    ↓
                                                 Polish
```

### Within Each User Story

1. Viết tests, xác nhận fail.
2. Domain rules trước use case.
3. Use case trước worker/API.
4. Independent story test trước checkpoint.

---

## Parallel Opportunities by Story

### Setup

```text
T001 version-matrix || T002 profile || T003 quality policy || T004 bindings
T005 gold expectations || T006 CRM GRANT || T007 gold customers SQL
```

### Foundational

```text
T009 contract artifacts || T010 legacy compatibility || T011 architecture fixtures
```

### US1

```text
T024 structured task contract || T025 outbox dispatch unit
```

### US2

```text
T034 preflight unit || T035 query safety unit
```

### US4

```text
T053 normalization unit || T054 normalized record contract
```

### US5

```text
T060 quality unit || T061 quality/event contract
```

### Polish

```text
T080 invariants || T082 README || T083 runbook
```

---

## Implementation Strategy

### Fastest Demonstrable Product (MVP)

1. Setup + Foundational.
2. US1 — pending command → `SENT` + reference task.
3. **STOP AND VALIDATE**: 0 CRM trong intake use case; 0 duplicate command.
4. US2 — gold 4 batches read-only.

### P1 Completion

1. US3 checkpoint/resume.
2. US4 normalize.
3. US5 quality gates.
4. US6 inspect API.
5. US7 E2E F007→F009.

### Scope Guardrails

- Không Polars, Pandera, LangGraph, LLM, OCR, Kafka, RapidFuzz.
- Không sửa `migrations/layer2/versions/f008_0001_layer2_intake.py`.
- Không import credential resolver / `layer1_catalog` từ Layer 2.
- Không gán `ProcessingRun` `SUCCEEDED`.
- Không POST `/api/v1/layer2/runs`.
- Không lưu full source/normalized rows trong operational JSONB.
- `IngestPublishedAsset` không gọi `ControlledDataAccessPort`.
- Fake staging trong unit; MinIO (hoặc contract-equivalent) cho acceptance US7.
