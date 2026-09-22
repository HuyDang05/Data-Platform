# Tasks: F006 — HITL Review & Metadata Enrichment

**Input**: Design documents from `specs/007-hitl-review-enrichment/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`  
**Scope choice**: Ưu tiên nghiệp vụ HITL (tạo task → queue/claim → package →
approve/edit/reject/more-context → verified + publish-eligibility). Không tạo task môi
trường, support runbook, timeout/retry matrix, SLA worker, maker-checker hai người bắt
buộc, OpenMetadata, ProcessingPlan, UI framework, hay security hardening ngoài tenant
concealment, domain eligibility seed và untrusted-content-as-data.

**Feature ID**: F006 (L1-M08). Thư mục spec: `007-hitl-review-enrichment`. Không implement
Catalog Publication F007.

**Tests**: Bắt buộc vì spec DoD yêu cầu unit/contract/integration/E2E, gold fixtures và
traceability. Trong mỗi user story, test được đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì chạm file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có story label
- Mọi task có đường dẫn cụ thể

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Pin profile IDs và gold review fixtures; không thêm runtime library, không
rebuild environment.

- [X] T001 [P] Ghi F006 profile IDs (API `6.0`, `review-policy-f006-v1`, `reviewers-f006-v1`, outbox schema `6.0`) trong `docs/version-matrix.md`
- [X] T002 [P] Tạo reviewer seed (steward-hr, steward-crm, steward-gov, steward-b), roles/domains và review policy (approval_count=1, sla 48h, no_auto_approve) trong `infra/fixtures/review/reviewers-f006-v1.json` và `infra/fixtures/review/review-policy-f006-v1.json`
- [X] T003 [P] Tạo gold expectations A–G (edit purpose, PII masked, conflict Finance/HR, reject, more-context, stale, concurrency) và owner/retention refs trong `infra/fixtures/review/gold-expectations.json` và `infra/fixtures/review/owners-retention-f006-v1.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: M08 domain/persistence, `/api/v6` shell, ports, ReviewIntake hook rỗng, lỗi
review. Không tạo OperationRun/task v4, không OpenMetadata SDK.

**Critical**: Hoàn tất phase này trước mọi user story.

- [X] T004 Viết migration tests nâng từ populated F005 schema, M08 tables (review_task, assignment, decision, vote, field_correction, verified_annotation, outbox, publish_eligibility) và guarded downgrade trong `tests/integration/layer1/test_f006_migrations.py`
- [X] T005 [P] Viết compatibility tests khóa `/api/v1`–`/api/v5` và task-v1/v2/v3 unchanged trong `tests/contract/test_f006_legacy_compatibility.py`
- [X] T006 [P] Viết domain tests ReviewTask status transitions, claim-before-decide, cấm auto-approve, REASSIGNED không terminal trong `tests/unit/layer1/test_f006_review_states.py`
- [X] T007 [P] Viết contract artifact tests OpenAPI v6, review-events, verified-annotation, publish-eligibility và reject proposal `VERIFIED` mutation trong `tests/contract/test_f006_contract_artifacts.py`
- [X] T008 Tạo migration `f006_0006_hitl_review` revises `f005_0005` trong `migrations/layer1/versions/f006_0006_hitl_review.py`
- [X] T009 Thêm F006 error catalog (`REVIEW_VERSION_CONFLICT`, `REASON_REQUIRED`, `REVIEWER_NOT_ELIGIBLE`, stale codes, …) trong `src/data_platform/layer1/contracts/errors.py`
- [X] T010 Hiện thực ReviewTask/status/priority/review-type enums, version/ETag rules trong `src/data_platform/layer1/domain/review_task.py` và `src/data_platform/layer1/domain/review_states.py`
- [X] T011 Hiện thực ReviewPolicy loader rules (routing type/priority, first-time, required_approval_count) trong `src/data_platform/layer1/domain/review_policy.py`
- [X] T012 Định nghĩa ports `review_store.py`, `reviewer_directory.py`, `review_outbox.py` và `review_intake.py` trong `src/data_platform/layer1/application/ports/`
- [X] T013 Mở rộng ORM mappings M08 trong `src/data_platform/layer1/infrastructure/db/models.py` và `src/data_platform/layer1/infrastructure/db/base.py`
- [X] T014 Hiện thực review-store repository stubs (insert task, load by tenant, bump version) trong `src/data_platform/layer1/infrastructure/db/repository.py`
- [X] T015 Tạo v6 contract primitives trong `src/data_platform/layer1/contracts/v6/common.py`, `src/data_platform/layer1/contracts/v6/review.py` và `src/data_platform/layer1/contracts/v6/__init__.py`
- [X] T016 Tạo `/api/v6` router shell, `X-Actor-ID` cho v6, mount song song v1–v5, không thay route cũ trong `src/data_platform/layer1/api/v6/router.py`, `src/data_platform/layer1/api/v6/review.py` và `src/data_platform/bootstrap.py`
- [X] T017 Wire file policy + reviewer directory adapters (no IAM) trong `src/data_platform/layer1/infrastructure/review/file_policy.py`, `src/data_platform/layer1/infrastructure/review/file_directory.py` và `src/data_platform/bootstrap.py`
- [X] T018 Mở rộng `scripts/verify_contracts.py` để validate OpenAPI v6 + events + eligibility + verified-annotation, giữ regression v1–v5/task-v1/v2/v3

**Checkpoint**: Schema/domain/v6 shell sẵn sàng; F000–F005 compatibility tests xanh.

---

## Phase 3: User Story 1 — Tạo ReviewTask từ classification result (Priority: P1) 🎯 MVP

**Goal**: Ingest F005 run/proposal idempotent thành ReviewTask đúng type/priority/fingerprints.

**Independent Test**: Fixture classification `PENDING_REVIEW` (không UI/OpenMetadata);
`POST /api/v6/classification-runs/{run_id}/review-tasks` tạo đúng một active task; replay
cùng key không duplicate.

- [X] T019 [P] [US1] Viết routing-to-task tests (PENDING_REVIEW, first-time, HIGH conflict → HIGH, Restricted → CRITICAL, unmapped → GOVERNANCE_DEFAULT, duplicate fingerprint) trong `tests/unit/layer1/test_f006_task_routing.py`
- [X] T020 [P] [US1] Viết contract tests ingest 201/200 idempotent trong `tests/contract/test_f006_ingest_api.py`
- [X] T021 [US1] Viết integration ingest + replay + ReviewIntake sau classify terminal trong `tests/integration/layer1/test_f006_ingest.py`
- [X] T022 [US1] Hiện thực eligibility-agnostic task factory từ proposal/route trong `src/data_platform/layer1/domain/review_policy.py` và `src/data_platform/layer1/application/use_cases/ingest_review_task.py`
- [X] T023 [US1] Hook `ReviewIntake` cuối `execute_classification` (không đổi proposal schema 5.0) trong `src/data_platform/layer1/application/use_cases/execute_classification.py`
- [X] T024 [US1] Persist ReviewTask + outbox `review.created` cùng transaction trong `src/data_platform/layer1/infrastructure/db/repository.py` và `src/data_platform/layer1/application/use_cases/ingest_review_task.py`
- [X] T025 [US1] Hiện thực POST ingest trên v6 trong `src/data_platform/layer1/api/v6/review.py`
- [X] T026 [US1] Viết E2E AC-001–AC-006 (duplicate event, default queue) trong `tests/e2e/test_f006_ingest.py`

**Checkpoint**: Có ReviewTask từ F005; 0 OpenMetadata; 0 duplicate active task.

---

## Phase 4: User Story 2 — Queue và claim task (Priority: P1)

**Goal**: Reviewer chỉ thấy task đúng tenant/domain; claim optimistic lock; reassign có reason.

**Independent Test**: Hai actor claim cùng version → một thành công; ngoài domain bị từ chối.

- [x] T027 [P] [US2] Viết eligibility tests (tenant, domain, role, GOVERNANCE_DEFAULT, mất quyền) trong `tests/unit/layer1/test_f006_eligibility.py`
- [x] T028 [P] [US2] Viết contract tests list/claim/reassign + If-Match trong `tests/contract/test_f006_queue_api.py`
- [x] T029 [US2] Viết integration two-actor claim race và reassign thiếu reason trong `tests/integration/layer1/test_f006_claim.py`
- [x] T030 [US2] Hiện thực ReviewerEligibility trong `src/data_platform/layer1/domain/eligibility.py`
- [x] T031 [US2] Hiện thực list queue (filter domain/priority/status/type) trong `src/data_platform/layer1/application/use_cases/list_review_queue.py`
- [x] T032 [US2] Hiện thực claim + reassign (version bump, assignment history, audit, `review.claimed`/`review.reassigned`) trong `src/data_platform/layer1/application/use_cases/claim_review_task.py` và `src/data_platform/layer1/application/use_cases/reassign_review_task.py`
- [x] T033 [US2] Wire GET list, POST claim/reassign trong `src/data_platform/layer1/api/v6/review.py`
- [x] T034 [US2] Viết E2E AC-007–AC-013 trong `tests/e2e/test_f006_queue_claim.py`

**Checkpoint**: Steward HR claim được task HR; steward khác domain 403/404; một winner.

---

## Phase 5: User Story 3 — Decision package (Priority: P1)

**Goal**: GET task trả asset, claims + confidence breakdown, evidence ACL, conflict, verified hiện có.

**Independent Test**: Fixture A/B/C package; unauthorized evidence `access_filtered`; HTML không execute.

- [x] T035 [P] [US3] Viết package assembly tests (per-claim evidence, ACL omit excerpt, diff verified vs proposal, untrusted flag) trong `tests/unit/layer1/test_f006_decision_package.py`
- [x] T036 [US3] Viết integration GET package ETag header + tenant concealment NOT_FOUND trong `tests/integration/layer1/test_f006_package.py`
- [x] T037 [US3] Hiện thực get DecisionPackage (reuse F004 access-filter, không retrieve mới) trong `src/data_platform/layer1/application/use_cases/get_decision_package.py`
- [x] T038 [US3] Wire GET `/api/v6/review-tasks/{task_id}` trong `src/data_platform/layer1/api/v6/review.py`
- [x] T039 [US3] Viết E2E AC-014–AC-019 Fixture A/B/C trong `tests/e2e/test_f006_package.py`

**Checkpoint**: Steward xem đủ để quyết định; không lộ evidence ngoài quyền.

---

## Phase 6: User Story 4 — Approve (Priority: P1)

**Goal**: APPROVE tạo VerifiedAnnotation + ReviewDecision; proposal không đổi; publish-eligibility; không OpenMetadata.

**Independent Test**: Approve không edit vẫn đủ traceability; GET lại proposal F005 nguyên vẹn.

- [ ] T040 [P] [US4] Viết domain tests APPROVE → VERIFIED links, proposal immutable, no auto-approve path trong `tests/unit/layer1/test_f006_approve.py`
- [ ] T041 [US4] Viết integration approve atomic (decision+annotation+audit+outbox) và rollback khi audit fail trong `tests/integration/layer1/test_f006_approve.py`
- [ ] T042 [US4] Hiện thực ReviewDecision/Vote P1 (count=1) trong `src/data_platform/layer1/domain/review_decision.py`
- [ ] T043 [US4] Hiện thực submit APPROVE + persist verified + `list_verified_annotations` đọc bảng M08 trong `src/data_platform/layer1/application/use_cases/submit_review_decision.py` và `src/data_platform/layer1/infrastructure/db/repository.py`
- [ ] T044 [US4] Ghi outbox `review.decided` + PublishEligibilityCommand trong cùng UoW trong `src/data_platform/layer1/infrastructure/db/repository.py`
- [ ] T045 [US4] Wire POST `/api/v6/review-tasks/{task_id}/decisions` (If-Match, Idempotency-Key) trong `src/data_platform/layer1/api/v6/review.py`
- [ ] T046 [US4] Viết E2E AC-020–AC-024 trong `tests/e2e/test_f006_approve.py`

**Checkpoint**: Demo approve; F006 không gọi catalog; proposal F005 không UPDATE value.

---

## Phase 7: User Story 5 — Approve with edits (Priority: P1)

**Goal**: FieldCorrection old/new/reason; verified = human value; controlled refs validate.

**Independent Test**: Fixture A sửa purpose; proposal cũ giữ; term ID invalid → 422.

- [ ] T047 [P] [US5] Viết correction tests (reason required, glossary/owner/retention invalid, field not on asset) trong `tests/unit/layer1/test_f006_corrections.py`
- [ ] T048 [US5] Viết integration Fixture A persist corrections + proposal row unchanged trong `tests/integration/layer1/test_f006_approve_edits.py`
- [ ] T049 [US5] Hiện thực FieldCorrection validation (glossary snapshot + owners-retention fixture) trong `src/data_platform/layer1/domain/review_decision.py`
- [ ] T050 [US5] Mở rộng `submit_review_decision.py` cho `APPROVE_WITH_EDITS` trong `src/data_platform/layer1/application/use_cases/submit_review_decision.py`
- [ ] T051 [US5] Viết E2E Fixture A AC-025–AC-029 trong `tests/e2e/test_f006_approve_edits.py`

**Checkpoint**: Purpose verified mới; proposal AI cũ còn; mỗi edit có reason.

---

## Phase 8: User Story 6 — Reject và request more context (Priority: P1)

**Goal**: REJECT không verified; MORE_CONTEXT phát event; F006 không retrieve/LLM.

**Independent Test**: Fixture D/E; spy zero F004/F005 invoke từ decide path.

- [ ] T052 [P] [US6] Viết action tests REJECT/REQUEST_MORE_CONTEXT reason bắt buộc, reject không insert verified trong `tests/unit/layer1/test_f006_reject_context.py`
- [ ] T053 [US6] Viết integration more-context outbox + không gọi retrieve/classify trong `tests/integration/layer1/test_f006_more_context.py`
- [ ] T054 [US6] Hiện thực REJECT và REQUEST_MORE_CONTEXT (task MORE_CONTEXT, `review.context_requested`) trong `src/data_platform/layer1/application/use_cases/submit_review_decision.py`
- [ ] T055 [US6] Re-review chain: ingest proposal mới + ReverificationLink, không overwrite decision cũ trong `src/data_platform/layer1/application/use_cases/ingest_review_task.py`
- [ ] T056 [US6] Viết E2E Fixture D/E AC-030–AC-034 trong `tests/e2e/test_f006_reject_context.py`

**Checkpoint**: Reject/audit xong; more-context chỉ là contract; không LLM trong F006.

---

## Phase 9: User Story 7 — Concurrency và version (Priority: P1)

**Goal**: Một final result; idempotent replay; late callback không ghi đè; conflict 409.

**Independent Test**: Fixture G hai reviewer version 3.

- [ ] T057 [P] [US7] Viết concurrency unit tests (stale If-Match, duplicate idempotency key, terminal reject) trong `tests/unit/layer1/test_f006_concurrency.py`
- [ ] T058 [US7] Viết integration two-decision race + late classification callback trong `tests/integration/layer1/test_f006_concurrency.py`
- [ ] T059 [US7] Enforce expected version trên claim/reassign/decide trong `src/data_platform/layer1/infrastructure/db/repository.py` và use cases claim/submit
- [ ] T060 [US7] Ignore/mark late intake after terminal task trong `src/data_platform/layer1/application/use_cases/ingest_review_task.py`
- [ ] T061 [US7] Viết E2E Fixture G AC-035–AC-039 trong `tests/e2e/test_f006_concurrency.py`

**Checkpoint**: Không hai final decisions; retry cùng key cùng decision_id.

---

## Phase 10: User Story 8 — SLA và stale re-review (Priority: P2; freshness P1)

**Goal**: Không auto-approve overdue; chặn approve stale; re-review link khi verified stale. Không SLA worker.

**Independent Test**: Fixture F chặn evidence superseded; unit test không có hàm auto-approve.

- [ ] T062 [P] [US8] Viết stale impact tests (evidence/asset/proposal fingerprint; unrelated field không stale all) trong `tests/unit/layer1/test_f006_stale.py`
- [ ] T063 [US8] Viết integration Fixture F submit → STALE/`EVIDENCE_STALE` trong `tests/integration/layer1/test_f006_stale.py`
- [ ] T064 [US8] Freshness check trên GET package và submit decide trong `src/data_platform/layer1/application/use_cases/get_decision_package.py` và `src/data_platform/layer1/application/use_cases/submit_review_decision.py`
- [ ] T065 [US8] Domain invariant `no_auto_approve` (không Celery overdue job) trong `src/data_platform/layer1/domain/review_policy.py` và `tests/unit/layer1/test_f006_no_auto_approve.py`
- [ ] T066 [US8] Viết E2E Fixture F (+ C stale/conflict) AC-018, AC-043–AC-045 trong `tests/e2e/test_f006_stale.py`

**Checkpoint**: Stale không approve; không job auto-approve. Fixture H overdue event **không** làm ở P1.

---

## Phase 11: User Story 9 — Feedback dataset an toàn (Priority: P2)

**Goal**: Sau decide ghi FeedbackRecord tối thiểu (labels/fingerprints); không secret/raw sample. Không export dashboard.

**Independent Test**: Sau Fixture A/D có row feedback; assert không chứa token/password.

- [ ] T067 [P] [US9] Viết feedback redaction tests trong `tests/unit/layer1/test_f006_feedback.py`
- [ ] T068 [US9] Persist FeedbackRecord sau decide (optional export API **không** làm) trong `src/data_platform/layer1/application/use_cases/submit_review_decision.py` và `src/data_platform/layer1/infrastructure/db/repository.py`
- [ ] T069 [US9] Viết integration AC-046–AC-047 trong `tests/integration/layer1/test_f006_feedback.py`

**Checkpoint**: Có feedback an toàn; không chặn demo nếu chỉ P1 A–G đã xanh — story này không blocking MVP.

---

## Phase 12: Polish & Cross-Cutting Validation

**Purpose**: Architecture, demo commands, acceptance. Không harden timeout/IAM/TLS/SLA/dashboard.

- [ ] T070 [P] Mở rộng architecture tests: domain không import FastAPI/SQLAlchemy; F006 không import OpenMetadata/LLM SDK; decide path không gọi retrieve trong `tests/architecture/test_boundaries.py`
- [ ] T071 [P] Invariants: tenant concealment, proposal rows immutable after decide, secret/raw restricted không trong outbox payload trong `tests/security/test_f006_core_invariants.py`
- [ ] T072 Thêm `f006-fixtures` và `f006-demo --fixture A|G` vào `scripts/dev.py` theo `specs/007-hitl-review-enrichment/quickstart.md`
- [ ] T073 [P] Cập nhật boundary F006 (HITL, publish-eligibility only) trong `README.md`
- [ ] T074 Chạy format/lint/type/unit/contract/integration/security/architecture/E2E tới khi gates xanh trong `src/`, `tests/` và `scripts/`
- [ ] T075 Chạy quickstart Fixture A + G và ghi `artifacts/f006/acceptance-report.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T001–T003 song song.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1; chặn mọi user story.
- **US1 Ingest**: Phụ thuộc Foundational; MVP.
- **US2 Queue/claim**: Cần US1 có task.
- **US3 Package**: Cần US1 task (+ verified rỗng cho đến US4).
- **US4 Approve**: Cần US2 claim + US3 package.
- **US5 Edits**: Cần US4 submit path.
- **US6 Reject/context**: Cần US4 submit path; parallelizable với US5.
- **US7 Concurrency**: Cần US2+US4 locking.
- **US8 Stale/no-auto-approve**: Cần US4 submit; freshness domain có thể code sớm.
- **US9 Feedback**: Sau US4/US5/US6 decide; P2.
- **Phase 12 — Polish**: P1 tối thiểu US1–US7 + US8 freshness.

### User Story Dependency Graph

```text
Setup → Foundational → US1 (Ingest)
                         ├→ US2 (Queue/claim) → US3 (Package) → US4 (Approve)
                         │                                            ├→ US5 (Edits)
                         │                                            ├→ US6 (Reject/context)
                         │                                            └→ US7 (Concurrency)
                         └→ US8 (Stale / no auto-approve) ←────────── US4
                                              ↓
                                           US9 (Feedback P2)
                                              ↓
                                           Polish
```

### Within Each User Story

1. Viết tests, xác nhận fail.
2. Domain rules trước use case.
3. Use case trước API.
4. Independent story test trước checkpoint.

---

## Parallel Opportunities by Story

### Setup

```text
T001 version-matrix || T002 reviewers/policy || T003 gold expectations
```

### Foundational

```text
T005 legacy compatibility || T006 state tests || T007 contract artifacts
```

### US1

```text
T019 routing tests || T020 ingest API contract tests
```

### US2

```text
T027 eligibility tests || T028 queue API contract tests
```

### US5 / US6

```text
T047 correction tests || T052 reject/context tests
```

### Polish

```text
T070 architecture || T071 invariants || T073 README
```

---

## Implementation Strategy

### Fastest Demonstrable Product (MVP)

1. Setup + Foundational.
2. US1 — ingest ReviewTask từ F005 `PENDING_REVIEW`.
3. **STOP AND VALIDATE**: Một task, replay idempotent.
4. US2 + US3 + US4 — claim, xem package, approve.
5. US5 Fixture A — demo cốt lõi khóa luận (sửa purpose `tbl_24`).

### P1 Completion

1. US6 reject/more-context.
2. US7 concurrency Fixture G.
3. US8 freshness Fixture F (không SLA worker).

### Incremental / P2

1. US9 feedback row.
2. Maker-checker count=2 và `review.overdue` **không** có trong list này.

### Scope Guardrails

- Không sửa nội dung AnnotationProposal F005.
- Không `VERIFIED` từ automation/LLM.
- Không gọi retrieve/classify/OpenMetadata/ProcessingPlan từ F006.
- Không đổi v1–v5 hay task v1/v2/v3.
- Không environment rebuild, timeout hardening, IAM/TLS, notification, dashboard.
- Không auto-approve overdue.
- `required_approval_count` lưu trên task; P1 luôn 1.
