# Tasks: F007 — Publish Metadata Catalog & Handoff

**Input**: Design documents from `specs/008-publish-catalog-handoff/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`  
**Scope choice**: Ưu tiên nghiệp vụ publish (eligibility → projection SQL → enqueue →
upsert catalog → ProcessingPlan READY → `layer1.asset.published`) cùng idempotency, outage
an toàn và ETag conflict. Không tạo task môi trường, Compose OpenMetadata, support
runbook, timeout/retry matrix mới, observability SLO, IAM/TLS, Layer 2 execution, hay
security hardening ngoài tenant concealment, `catalog:publish` seed và no-secret.

**Feature ID**: F007 (L1-M09). Thư mục spec: `008-publish-catalog-handoff`. Không implement
HITL F006 và không thực thi ProcessingPlan.

**Tests**: Bắt buộc vì spec DoD yêu cầu unit/contract/integration/E2E, gold fixtures và
traceability. Trong mỗi user story, test được đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì chạm file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có story label
- Mọi task có đường dẫn cụ thể

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Pin profile IDs và gold publication fixtures; không thêm runtime library, không
rebuild environment.

- [ ] T001 [P] Ghi F007 profile IDs (API `7.0`, `publication-policy-f007-v1`, `catalog-mapping-f007-v1`, `catalog.fake.v1`, ProcessingPlan `1.0`) trong `docs/version-matrix.md`
- [ ] T002 [P] Tạo publication policy (allow_verified, provisional off, no overwrite ETag) và SQL mapping TABLE/VIEW trong `infra/fixtures/publication/publication-policy-f007-v1.json` và `infra/fixtures/publication/catalog-mapping-f007-v1.json`
- [ ] T003 [P] Tạo publisher seed (`steward-hr`, `steward-crm`, `platform-admin` + `catalog:publish`) và gold expectations A/B/F/G trong `infra/fixtures/publication/publishers-f007-v1.json` và `infra/fixtures/publication/gold-expectations.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: M09 domain/persistence, `/api/v7` shell, ports, fake catalog, lỗi publication.
Không thêm OperationType, không task v4, không OpenMetadata SDK.

**Critical**: Hoàn tất phase này trước mọi user story.

- [ ] T004 Viết migration tests nâng từ populated F006 schema, M09 tables (publication, attempt, projection, catalog_reference, processing_plan, publication_outbox, reconciliation_report) và guarded downgrade trong `tests/integration/layer1/test_f007_migrations.py`
- [ ] T005 [P] Viết compatibility tests khóa `/api/v1`–`/api/v6` và task-v1/v2/v3 unchanged trong `tests/contract/test_f007_legacy_compatibility.py`
- [ ] T006 [P] Viết domain tests Publication status transitions (PENDING→PUBLISHING→SUCCEEDED, SUCCEEDED ↛ PUBLISHING, RETRYING/FAILED/CONFLICT) trong `tests/unit/layer1/test_f007_publication_states.py`
- [ ] T007 [P] Viết contract artifact tests OpenAPI v7, catalog-publication-task, processing-plan v1, publication-events trong `tests/contract/test_f007_contract_artifacts.py`
- [ ] T008 Tạo migration `f007_0007_catalog_publication` revises `f006_0006` trong `migrations/layer1/versions/f007_0007_catalog_publication.py`
- [ ] T009 Thêm F007 error catalog (`PUBLICATION_NOT_ELIGIBLE`, `CATALOG_ETAG_CONFLICT`, `CATALOG_UNAVAILABLE`, `PROCESSING_PLAN_INVALID`, `CATALOG_MAPPING_UNSUPPORTED`, …) trong `src/data_platform/layer1/contracts/errors.py`
- [ ] T010 Hiện thực Publication/status/attempt rules trong `src/data_platform/layer1/domain/publication.py` và `src/data_platform/layer1/domain/publication_states.py`
- [ ] T011 Hiện thực PublicationEligibility (re-check tenant, version, VERIFIED, glossary, mapping, no latest) trong `src/data_platform/layer1/domain/publication_eligibility.py`
- [ ] T012 Hiện thực DesiredCatalogProjection fingerprint `sha256-jcs-f007-v1` và FQN tenant-scoped trong `src/data_platform/layer1/domain/catalog_projection.py`
- [ ] T013 Hiện thực ProcessingPlan v1 domain (DRAFT/READY, no credential fields) trong `src/data_platform/layer1/domain/processing_plan.py`
- [ ] T014 Định nghĩa ports `external_catalog.py`, `publication_store.py`, `publication_outbox.py` trong `src/data_platform/layer1/application/ports/`
- [ ] T015 Mở rộng ORM mappings M09 trong `src/data_platform/layer1/infrastructure/db/models.py` và `src/data_platform/layer1/infrastructure/db/base.py`
- [ ] T016 Hiện thực publication-store repository stubs (insert PENDING, load by tenant/idempotency, append attempt) trong `src/data_platform/layer1/infrastructure/db/repository.py`
- [ ] T017 Tạo v7 contract primitives trong `src/data_platform/layer1/contracts/v7/common.py`, `src/data_platform/layer1/contracts/v7/publication.py`, `src/data_platform/layer1/contracts/v7/processing_plan.py` và `src/data_platform/layer1/contracts/v7/__init__.py`
- [ ] T018 Tạo `/api/v7` router shell, reuse LocalBearer + `X-Actor-ID`, mount song song v1–v6 trong `src/data_platform/layer1/api/v7/router.py`, `src/data_platform/layer1/api/v7/publication.py` và `src/data_platform/bootstrap.py`
- [ ] T019 Wire file policy/mapping/publisher directory + `catalog.fake.v1` trong `src/data_platform/layer1/infrastructure/catalog/fake.py`, `src/data_platform/layer1/infrastructure/publication/file_policy.py` và `src/data_platform/bootstrap.py`
- [ ] T020 Mở rộng `scripts/verify_contracts.py` để validate OpenAPI v7 + task + plan + events, giữ regression v1–v6/task-v1/v2/v3

**Checkpoint**: Schema/domain/v7 shell/fake catalog sẵn sàng; F000–F006 compatibility tests xanh.

---

## Phase 3: User Story 1 — Publish SQL asset đã VERIFIED (Priority: P1) 🎯 MVP

**Goal**: Steward enqueue đúng `asset_version`; worker upsert fake Table; lưu catalog_ref; không chờ catalog trong HTTP.

**Independent Test**: Fixture A `tbl_24` VERIFIED; `POST /api/v7/assets/{id}:publish` trả 202; worker → SUCCEEDED; GET status có catalog_ref; thiếu `asset_version` → 422.

- [ ] T021 [P] [US1] Viết eligibility tests (VERIFIED ok, REJECTED/BLOCKED/no version fail, glossary unapproved fail, re-check before write) trong `tests/unit/layer1/test_f007_eligibility.py`
- [ ] T022 [P] [US1] Viết SQL projection/mapping tests (columns, owner/domain/glossary/tags/trust, FQN không dùng display name) trong `tests/unit/layer1/test_f007_sql_projection.py`
- [ ] T023 [P] [US1] Viết contract tests publish 202/422 và GET status trong `tests/contract/test_f007_publish_api.py`
- [ ] T024 [US1] Viết integration enqueue + worker fake upsert Table cho Fixture A trong `tests/integration/layer1/test_f007_publish_sql.py`
- [ ] T025 [US1] Hiện thực `enqueue_publication` (scope `catalog:publish`, eligibility, projection, PENDING, dispatch) trong `src/data_platform/layer1/application/use_cases/enqueue_publication.py`
- [ ] T026 [US1] Hiện thực `execute_publication` upsert fake catalog + persist reference khi success trong `src/data_platform/layer1/application/use_cases/execute_publication.py`
- [ ] T027 [US1] Hiện thực worker `catalog_publish` (không đụng task v1–v3) trong `src/data_platform/layer1/workers/catalog_publish_task.py` và `src/data_platform/layer1/workers/operation_task.py`
- [ ] T028 [US1] Wire POST `:publish`, GET publication, GET list-by-asset trong `src/data_platform/layer1/api/v7/publication.py`
- [ ] T029 [US1] Hiện thực GET publication status use case trong `src/data_platform/layer1/application/use_cases/get_publication.py`
- [ ] T030 [US1] Viết E2E Fixture A AC SQL mapping trong `tests/e2e/test_f007_publish_sql.py`

**Checkpoint**: Demo enqueue → fake Table cho `tbl_24`; HTTP không gọi catalog; 0 Layer 2 execute.

---

## Phase 4: User Story 2 — Publish lại không tạo duplicate (Priority: P1)

**Goal**: Cùng idempotency key/desired version không tạo publication, catalog entity, READY plan hay logical event trùng.

**Independent Test**: Replay publish cùng key → 200 cùng `publication_id`; worker giao lại không tạo Table thứ hai.

- [ ] T031 [P] [US2] Viết idempotency unit tests (same key, same desired version, duplicate worker delivery) trong `tests/unit/layer1/test_f007_idempotency.py`
- [ ] T032 [US2] Viết integration replay HTTP + duplicate Celery delivery trong `tests/integration/layer1/test_f007_idempotency.py`
- [ ] T033 [US2] Enforce unique (tenant, idempotency_key) và FQN upsert trong `src/data_platform/layer1/infrastructure/db/repository.py` và `src/data_platform/layer1/infrastructure/catalog/fake.py`
- [ ] T034 [US2] Worker skip catalog create khi publication đã SUCCEEDED trong `src/data_platform/layer1/application/use_cases/execute_publication.py`
- [ ] T035 [US2] Viết E2E replay AC-002 trong `tests/e2e/test_f007_idempotency.py`

**Checkpoint**: Retry/replay exactly-once-effective trên entity và publication id.

---

## Phase 5: User Story 3 — Layer 2 nhận ProcessingPlan (Priority: P1)

**Goal**: Plan v1 READY chỉ sau catalog SUCCEEDED; event `layer1.asset.published`; 0 credential; consumer contract.

**Independent Test**: GET plan schema `1.0` READY; event có asset/version/catalog_ref/plan id; secret scan pass; Fixture B không sample.

- [ ] T036 [P] [US3] Viết ProcessingPlan validation tests (required fields, READY only after catalog, unsupported schema reject) trong `tests/unit/layer1/test_f007_processing_plan.py`
- [ ] T037 [P] [US3] Viết secret-exclusion tests (password/token/api_key không trong projection/plan/event) trong `tests/unit/layer1/test_f007_secret_exclusion.py`
- [ ] T038 [P] [US3] Viết contract tests GET plan + `layer1.asset.published` envelope trong `tests/contract/test_f007_handoff_contract.py`
- [ ] T039 [US3] Viết integration Fixture B PII tags + quality gates + no sample description trong `tests/integration/layer1/test_f007_processing_plan.py`
- [ ] T040 [US3] Build plan DRAFT→READY và chặn published event nếu plan invalid trong `src/data_platform/layer1/application/use_cases/execute_publication.py` và `src/data_platform/layer1/domain/processing_plan.py`
- [ ] T041 [US3] Ghi outbox `catalog.publication_succeeded` rồi `layer1.asset.published` cùng UoW trong `src/data_platform/layer1/infrastructure/db/repository.py`
- [ ] T042 [US3] Wire GET `/api/v7/processing-plans/{plan_id}` trong `src/data_platform/layer1/api/v7/publication.py` và `src/data_platform/layer1/application/use_cases/get_processing_plan.py`
- [ ] T043 [US3] Viết E2E AC plan + event + Fixture B trong `tests/e2e/test_f007_handoff.py`

**Checkpoint**: Layer 2 consumer tests đọc được plan/event; 0 secret; 0 sample.

---

## Phase 6: User Story 4 — An toàn khi catalog tạm lỗi (Priority: P1)

**Goal**: Catalog 503 → RETRYING; verified nội bộ nguyên; không `layer1.asset.published`; attempt history giữ.

**Independent Test**: Fixture G fake inject 503; GET publication RETRYING; annotations VERIFIED còn.

- [ ] T044 [P] [US4] Viết retryable vs permanent error tests (`CATALOG_UNAVAILABLE` retry, mapping/payload/auth không blind retry) trong `tests/unit/layer1/test_f007_catalog_errors.py`
- [ ] T045 [US4] Viết integration Fixture G 503 + verified rows unchanged + no published event trong `tests/integration/layer1/test_f007_catalog_outage.py`
- [ ] T046 [US4] Map adapter errors → RETRYING/FAILED, append PublicationAttempt, không xóa metadata nội bộ trong `src/data_platform/layer1/application/use_cases/execute_publication.py`
- [ ] T047 [US4] Fake catalog 503 inject hook trong `src/data_platform/layer1/infrastructure/catalog/fake.py`
- [ ] T048 [US4] Wire POST `:retry` (giữ attempt history, re-check eligibility) trong `src/data_platform/layer1/application/use_cases/retry_publication.py` và `src/data_platform/layer1/api/v7/publication.py`
- [ ] T049 [US4] Viết E2E Fixture G AC-003 trong `tests/e2e/test_f007_catalog_outage.py`

**Checkpoint**: Outage không mất VERIFIED; không success event giả.

---

## Phase 7: User Story 5 — Conflict ETag không ghi đè im lặng (Priority: P1)

**Goal**: ETag cũ → CONFLICT; không overwrite; report internal/external version + field diff.

**Independent Test**: Fixture F; fake entity etag đổi; publish update CONFLICT.

- [ ] T050 [P] [US5] Viết ETag conflict unit tests (no overwrite, report fields) trong `tests/unit/layer1/test_f007_etag_conflict.py`
- [ ] T051 [US5] Viết integration Fixture F conflict + reconciliation_report row trong `tests/integration/layer1/test_f007_etag_conflict.py`
- [ ] T052 [US5] Enforce If-Match ETag trên fake upsert và `CATALOG_WRITE_AMBIGUOUS` GET-by-FQN trước retry create trong `src/data_platform/layer1/infrastructure/catalog/fake.py` và `src/data_platform/layer1/application/use_cases/execute_publication.py`
- [ ] T053 [US5] Persist ReconciliationReport tối thiểu khi CONFLICT trong `src/data_platform/layer1/infrastructure/db/repository.py`
- [ ] T054 [US5] Viết E2E Fixture F AC-004 trong `tests/e2e/test_f007_etag_conflict.py`

**Checkpoint**: Silent overwrite = 0; steward thấy CONFLICT + diff.

---

## Phase 8: User Story 2b — Catalog thành công nhưng outbox retry (Priority: P1, US2)

**Goal**: Broker fail sau catalog success: không recreate entity/plan; outbox retry; một published event hiệu lực.

**Independent Test**: Mark outbox FAILED then dispatcher retry; catalog FQN count = 1; event_id ổn định.

- [ ] T055 [P] [US2] Viết outbox state tests (PENDING→SENT, retry FAILED, no catalog recreate) trong `tests/unit/layer1/test_f007_outbox.py`
- [ ] T056 [US2] Viết integration catalog success + outbox fail rồi replay trong `tests/integration/layer1/test_f007_outbox_replay.py`
- [ ] T057 [US2] In-process outbox dispatcher P1 (không Kafka) trong `src/data_platform/layer1/application/use_cases/dispatch_publication_outbox.py`
- [ ] T058 [US2] Viết E2E AC-007 broker fail trong `tests/e2e/test_f007_outbox_replay.py`

**Checkpoint**: CR-09: event không mất; catalog/plan không duplicate.

---

## Phase 9: User Story 6 — Trust state và version mới (Priority: P2)

**Goal**: STALE không trình bày VERIFIED; asset version mới cập nhật cùng FQN khi identity không đổi.

**Independent Test**: Annotation STALE → catalog trust STALE; plan cũ không READY hiện hành.

- [ ] T059 [P] [US6] Viết trust-state/versioning tests trong `tests/unit/layer1/test_f007_trust_versioning.py`
- [ ] T060 [US6] Cập nhật projection trust_state và supersede plan khi STALE trong `src/data_platform/layer1/domain/catalog_projection.py` và `src/data_platform/layer1/application/use_cases/execute_publication.py`
- [ ] T061 [US6] Viết integration version mới cùng FQN trong `tests/integration/layer1/test_f007_trust_versioning.py`

**Checkpoint**: Catalog không pretend VERIFIED khi nội bộ STALE. Không blocking MVP.

---

## Phase 10: User Story 7 — Deprecated lifecycle (Priority: P2)

**Goal**: Missing threshold → catalog deprecated; không hard-delete; lịch sử publication còn.

**Independent Test**: Policy 3 missing runs; fake entity `DEPRECATED`; GET publication history 200.

- [ ] T062 [P] [US7] Viết deprecation tests (no hard delete) trong `tests/unit/layer1/test_f007_deprecation.py`
- [ ] T063 [US7] Lifecycle mark deprecated trên fake catalog trong `src/data_platform/layer1/application/use_cases/deprecate_catalog_entity.py` và `src/data_platform/layer1/infrastructure/catalog/fake.py`
- [ ] T064 [US7] Viết integration AC-005 trong `tests/integration/layer1/test_f007_deprecation.py`

**Checkpoint**: Không hard-delete. Không blocking MVP.

---

## Phase 11: User Story 8 — Reconcile catalog drift (Priority: P2)

**Goal**: So desired vs external; report missing/version/field; không kéo governed fields.

**Independent Test**: Drift fixture → report INTERNAL_NEWER/DRIFT/EXTERNAL_MISSING; verified annotation không đổi.

- [ ] T065 [P] [US8] Viết reconciliation result tests trong `tests/unit/layer1/test_f007_reconciliation.py`
- [ ] T066 [US8] Hiện thực compare fingerprint/ETag/fields trong `src/data_platform/layer1/application/use_cases/reconcile_publication.py`
- [ ] T067 [US8] Viết integration AC-008 trong `tests/integration/layer1/test_f007_reconciliation.py`

**Checkpoint**: Có report audit được. Không blocking MVP. Bidirectional fields vẫn rỗng.

---

## Phase 12: User Story 9 — Provisional publication (Priority: P3)

**Goal**: Policy on → PROVISIONAL hiện rõ, không VERIFIED; P1 policy off từ chối.

- [ ] T068 [P] [US9] Viết provisional policy tests trong `tests/unit/layer1/test_f007_provisional.py`
- [ ] T069 [US9] Tôn trọng `allow_provisional` trong `src/data_platform/layer1/domain/publication_eligibility.py`

**Checkpoint**: Default P1 tắt. Không blocking MVP.

---

## Phase 13: User Story 10 — Mapping PDF, REST, MCP (Priority: P3)

**Goal**: Unsupported P1 trả `CATALOG_MAPPING_UNSUPPORTED`; P3 keys sẵn trong mapping file.

**Independent Test**: PDF/REST/MCP publish → 422 mapping; 0 invoke tool/endpoint.

- [ ] T070 [P] [US10] Viết unsupported mapping tests (no silent drop, no invoke) trong `tests/unit/layer1/test_f007_unsupported_mapping.py`
- [ ] T071 [US10] Trả `CATALOG_MAPPING_UNSUPPORTED` từ eligibility/mapping trong `src/data_platform/layer1/domain/catalog_projection.py`
- [ ] T072 [US10] Optional REST adapter stub (không bật default) trong `src/data_platform/layer1/infrastructure/catalog/openmetadata_rest.py`

**Checkpoint**: SQL P1 không regress. Fixtures C–E không gate P1.

---

## Phase 14: Polish & Cross-Cutting Validation

**Purpose**: Architecture, demo commands, acceptance. Không harden timeout/IAM/TLS/OM-live.

- [ ] T073 [P] Mở rộng architecture tests: domain không import FastAPI/SQLAlchemy/HTTPX/Celery; F007 không import OpenMetadata SDK; không Layer 2 package trong `tests/architecture/test_boundaries.py`
- [ ] T074 [P] Invariants: tenant FQN isolation, GET concealment, 0 secret trong projection/plan/outbox trong `tests/security/test_f007_core_invariants.py`
- [ ] T075 Thêm `f007-fixtures` và `f007-demo --fixture A|F|G` vào `scripts/dev.py` theo `specs/008-publish-catalog-handoff/quickstart.md`
- [ ] T076 [P] Cập nhật boundary F007 (catalog projection + ProcessingPlan, không Layer 2 execute) trong `README.md`
- [ ] T077 Chạy format/lint/type/unit/contract/integration/security/architecture/E2E tới khi gates xanh trong `src/`, `tests/` và `scripts/`
- [ ] T078 Chạy quickstart Fixture A + F + G và ghi `artifacts/f007/acceptance-report.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T001–T003 song song.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1; chặn mọi user story.
- **US1 Publish SQL**: Phụ thuộc Foundational; MVP.
- **US2 Idempotency**: Cần US1 persist + worker.
- **US3 ProcessingPlan/event**: Cần US1 success path.
- **US4 Outage**: Cần US1 execute_publication.
- **US5 ETag**: Cần US1 upsert + fake catalog.
- **US2 outbox replay (Phase 8)**: Cần US3 insert published event.
- **US6–US8 P2**: Sau P1 success path.
- **US9–US10 P3**: Không blocking.
- **Phase 14 — Polish**: P1 tối thiểu US1–US5 + outbox replay.

### User Story Dependency Graph

```text
Setup → Foundational → US1 (Publish SQL)
                         ├→ US2 (Idempotency) → US2 outbox replay ← US3
                         ├→ US3 (Plan + published event)
                         ├→ US4 (Catalog outage)
                         └→ US5 (ETag conflict)
                                ↓
                         US6 trust/version (P2)
                         US7 deprecate (P2)
                         US8 reconcile (P2)
                         US9 provisional (P3)
                         US10 mapping mở rộng (P3)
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
T001 version-matrix || T002 policy/mapping || T003 publishers/gold
```

### Foundational

```text
T005 legacy compatibility || T006 state tests || T007 contract artifacts
```

### US1

```text
T021 eligibility tests || T022 projection tests || T023 publish API contract tests
```

### US3

```text
T036 plan tests || T037 secret tests || T038 handoff contract tests
```

### US4 / US5 (after US1)

```text
T044 catalog error tests || T050 ETag tests
```

### Polish

```text
T073 architecture || T074 invariants || T076 README
```

---

## Implementation Strategy

### Fastest Demonstrable Product (MVP)

1. Setup + Foundational.
2. US1 — publish Fixture A SQL VERIFIED lên fake catalog.
3. **STOP AND VALIDATE**: 202 enqueue, SUCCEEDED, catalog_ref, Table mapping.
4. US3 — ProcessingPlan READY + `layer1.asset.published`.
5. US2 — replay không duplicate.

### P1 Completion

1. US4 Fixture G outage.
2. US5 Fixture F ETag.
3. US2 outbox replay sau catalog success.

### Incremental / P2–P3

1. US6–US8 trust/deprecate/reconcile.
2. US9 provisional, US10 PDF/REST/MCP — **không** có trong DoD P1.

### Scope Guardrails

- Không classify, HITL decide, LLM, retrieve, MCP/REST invoke.
- Không thực thi ProcessingPlan / Layer 2.
- Không đổi v1–v6 hay task v1/v2/v3.
- Không OpenMetadata SDK / Compose OM / Kafka.
- Không environment rebuild, timeout hardening, IAM/TLS, dashboard.
- Không hard-delete catalog; không silent overwrite ETag.
- Fake catalog là default; REST adapter stub không bật P1.
