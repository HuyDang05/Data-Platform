# Tasks: F005 — Semantic Metadata Classification

**Input**: Design documents from `specs/006-semantic-metadata-classification/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`  
**Scope choice**: Ưu tiên pipeline nghiệp vụ (rules → glossary → context → LLM optional →
confidence/conflict → route). Không tạo task môi trường, support runbook, timeout/retry
matrix, LangChain, glossary CRUD, ReviewTask, OpenMetadata hay security hardening ngoài
secret/PII gate, tenant concealment và untrusted-content-as-data.

**Tests**: Bắt buộc vì spec DoD yêu cầu unit/contract/integration/E2E, gold fixtures và
traceability. Trong mỗi user story, test được đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì chạm file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có story label
- Mọi task có đường dẫn cụ thể

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Pin profile IDs và gold classification fixtures; không thêm runtime library,
không rebuild environment.

- [X] T001 [P] Ghi F005 profile IDs (API `5.0`, task v3, `rules-f005-v1`, `glossary-f005-v1`, `classification-policy-f005-v1`, `prompt-classify-f005.v1`, `llm.disabled.v1`, `llm.fake-structured.v1`, `llm.openai-compatible.v1`) trong `docs/version-matrix.md`
- [X] T002 [P] Tạo glossary snapshot đóng (HR/Payroll/Customer/Sales/Returns terms, synonyms, abbreviations) trong `infra/fixtures/classification/glossary-f005-v1.json`
- [X] T003 [P] Tạo gold asset refs, expected claims/routes A–H và synthetic credential-like H trong `infra/fixtures/classification/gold-assets.json`, `infra/fixtures/classification/gold-expectations.json` và `infra/fixtures/classification/prompt-injection-chunk.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: M07 domain/persistence, `CLASSIFY_ASSET` trên shared run, `/api/v5` shell và
ports. Không tạo asset/context/run engine mới.

**Critical**: Hoàn tất phase này trước mọi user story.

- [X] T004 Viết migration tests nâng từ populated F004 schema, `classify_asset` operation check, M07 tables và guarded downgrade trong `tests/integration/layer1/test_f005_migrations.py`
- [X] T005 [P] Viết compatibility tests khóa `/api/v1`–`/api/v4` và task-v1/task-v2 unchanged trong `tests/contract/test_f005_legacy_compatibility.py`
- [X] T006 [P] Viết domain tests ClassificationRun stage, fingerprint, cấm `VERIFIED`, mode/degraded flags trong `tests/unit/layer1/test_f005_run_states.py`
- [X] T007 [P] Viết contract artifact tests cho OpenAPI v5, task-v3 reference-only, AnnotationProposal `5.0` và reject `verification_status=VERIFIED` trong `tests/contract/test_f005_contract_artifacts.py`
- [X] T008 Tạo migration `f005_0005_semantic_classification` cho operation_type `classify_asset`, classification_run, rule_signal, glossary_candidate, semantic_claim, evidence_link, conflict_report, safety_decision, annotation_proposal trong `migrations/layer1/versions/f005_0005_semantic_classification.py`
- [X] T009 Thêm `OperationType.CLASSIFY_ASSET`, classify request fingerprint (tenant/asset/version/mode/policy) và F005 error catalog trong `src/data_platform/layer1/domain/operation.py` và `src/data_platform/layer1/contracts/errors.py`
- [X] T010 Hiện thực ClassificationRun, ClassificationMode, stage enum, InputFingerprint và ComponentVersionSet trong `src/data_platform/layer1/domain/classification.py`
- [X] T011 Định nghĩa ports `glossary_snapshot.py`, `llm_classifier.py` và `classification_store.py` trong `src/data_platform/layer1/application/ports/`
- [X] T012 Mở rộng ORM mappings M07 trong `src/data_platform/layer1/infrastructure/db/models.py` và `src/data_platform/layer1/infrastructure/db/base.py`
- [X] T013 Hiện thực classification-store repository stubs: load asset version by tenant, persist run/signals/claims by reference (không raw sample) trong `src/data_platform/layer1/infrastructure/db/repository.py`
- [X] T014 Tạo v5 contract primitives trong `src/data_platform/layer1/contracts/v5/common.py`, `src/data_platform/layer1/contracts/v5/classification.py` và `src/data_platform/layer1/contracts/v5/__init__.py`
- [X] T015 Tạo `/api/v5` router shell, mount song song v1–v4, không thay route cũ trong `src/data_platform/layer1/api/v5/router.py`, `src/data_platform/layer1/api/v5/__init__.py`, `src/data_platform/layer1/api/v5/classification.py` và `src/data_platform/bootstrap.py`
- [X] T016 Thêm worker `classify_asset_task.py` và dispatch `CLASSIFY_ASSET` mà không đổi task v1/v2 trong `src/data_platform/layer1/workers/classify_asset_task.py`, `src/data_platform/layer1/workers/operation_task.py` và `src/data_platform/layer1/infrastructure/queue/publisher.py`
- [X] T017 Wire `llm.disabled.v1` và file glossary snapshot adapter tại `src/data_platform/layer1/infrastructure/llm/disabled.py`, `src/data_platform/layer1/infrastructure/glossary/file_snapshot.py` và `src/data_platform/bootstrap.py`
- [X] T018 Mở rộng `scripts/verify_contracts.py` để validate OpenAPI v5, task-v3 và `contracts/annotation-proposal.schema.json` đồng thời giữ regression v1–v4/task-v1/v2

**Checkpoint**: Schema/domain/v5 shell sẵn sàng; F000–F004 compatibility tests xanh.

---

## Phase 3: User Story 1 — Phân loại bằng deterministic rules (Priority: P1) 🎯 MVP

**Goal**: `RULE_ONLY` tạo RuleSignals + proposal từ metadata kỹ thuật, không glossary/context/LLM.

**Independent Test**: Fixture B hoặc A không ContextPackage; `POST /api/v5/assets/{id}/classifications` mode `RULE_ONLY`; có PII/HR signals; method không ghi `LLM`.

- [X] T019 [P] [US1] Viết rule tests email/phone PII, `ma_nv`/`hsl`/`bhxh` HR-Payroll, credential-like safety, determinism cùng fingerprint trong `tests/unit/layer1/test_f005_rules.py`
- [X] T020 [P] [US1] Viết v5 contract tests start/poll/get-proposal và task-v3 no-payload trong `tests/contract/test_f005_classify_api.py`
- [X] T021 [US1] Viết integration `RULE_ONLY` persist signals, reject latest-without-version, tenant not-found trong `tests/integration/layer1/test_f005_rule_only.py`
- [X] T022 [US1] Hiện thực deterministic rule engine `rules-f005-v1` trong `src/data_platform/layer1/domain/rules.py` và secret/PII patterns trong `src/data_platform/layer1/domain/safety.py`
- [X] T023 [US1] Hiện thực start-classification (resolve asset version, idempotency, enqueue task-v3) trong `src/data_platform/layer1/application/use_cases/start_classification.py`
- [X] T024 [US1] Hiện thực execute pipeline skeleton: validate input → rules → persist proposal `PROPOSED` trong `src/data_platform/layer1/application/use_cases/execute_classification.py` và `src/data_platform/layer1/workers/classify_asset_task.py`
- [X] T025 [US1] Hiện thực GET run/proposal/cancel trên shared cancel trong `src/data_platform/layer1/application/use_cases/get_classification.py` và `src/data_platform/layer1/api/v5/classification.py`
- [X] T026 [US1] Seeder map gold assets F001–F003 vào classify demo (không register source mới) trong `scripts/dev.py`
- [X] T027 [US1] Viết E2E `RULE_ONLY` Fixture B PII + AC-001–AC-004 trong `tests/e2e/test_f005_rule_only.py`

**Checkpoint**: Demo rule-only độc lập; không cần glossary/LLM.

---

## Phase 4: User Story 2 — Match Business Glossary / taxonomy đóng (Priority: P1)

**Goal**: `RULE_GLOSSARY` map term ID đã có; exact thắng fuzzy; `UNMAPPED_TERM` không tạo term.

**Independent Test**: Cùng asset US1 với snapshot `glossary-f005-v1.json`; không LLM.

- [X] T028 [P] [US2] Viết matching tests exact/normalized/synonym/abbrev/fuzzy-threshold, constraint reject, unmapped trong `tests/unit/layer1/test_f005_glossary.py`
- [X] T029 [US2] Viết integration glossary unavailable → rules vẫn chạy + degraded; last-known-good snapshot trong `tests/integration/layer1/test_f005_glossary.py`
- [X] T030 [US2] Hiện thực closed-taxonomy matcher trong `src/data_platform/layer1/domain/glossary.py`
- [X] T031 [US2] Load snapshot file + persist GlossaryCandidate trong `src/data_platform/layer1/infrastructure/glossary/file_snapshot.py` và `src/data_platform/layer1/application/use_cases/execute_classification.py`
- [X] T032 [US2] Viết E2E `RULE_GLOSSARY` Fixture A/B term IDs, AC-005–AC-009 trong `tests/e2e/test_f005_glossary.py`

**Checkpoint**: Closed taxonomy; 0 glossary term mới.

---

## Phase 5: User Story 3 — ContextPackage làm evidence theo claim (Priority: P1)

**Goal**: Validate F004 package; EvidenceLink per claim; no fake citation; tối đa một expanded retrieval.

**Independent Test**: So `RULE_GLOSSARY` vs `RULE_GLOSSARY_CONTEXT` trên Fixture A.

- [X] T033 [P] [US3] Viết tests package sai version/tenant, superseded, CONTEXT_NOT_FOUND, injection-as-data, một expanded retrieval trong `tests/unit/layer1/test_f005_context.py`
- [X] T034 [US3] Viết integration Fixture A evidence IDs per claim, không dump evidence chung trong `tests/integration/layer1/test_f005_context.py`
- [X] T035 [US3] Hiện thực ContextPackage validation + EvidenceLink builder trong `src/data_platform/layer1/domain/classification.py` (hoặc module context helper cùng package) và `src/data_platform/layer1/application/use_cases/execute_classification.py`
- [X] T036 [US3] Gọi tối đa một `retrieve_context` F004 khi confidence < 0.60 vì thiếu context; lưu expanded retrieval id trong `src/data_platform/layer1/application/use_cases/execute_classification.py`
- [X] T037 [US3] Viết E2E Fixture A `RULE_GLOSSARY_CONTEXT` AC-010–AC-017 trong `tests/e2e/test_f005_context.py`

**Checkpoint**: `tbl_24` có evidence HR/Payroll; F005 không parse tài liệu.

---

## Phase 6: User Story 4 — Structured LLM proposal khi được phép (Priority: P1)

**Goal**: `FULL` + fake/compat adapter trả structured claims; repair 1 lần; không tool; không `VERIFIED`.

**Independent Test**: `--llm fake` trên Fixture A; schema hợp lệ; 0 MCP/REST/DB call.

- [X] T038 [P] [US4] Viết LLM output schema/enum/range/term/field/VERIFIED-reject tests và repair-once trong `tests/unit/layer1/test_f005_llm_output.py`
- [X] T039 [P] [US4] Viết safety-gate tests: secret block LLM, restricted sample không vào prompt trong `tests/unit/layer1/test_f005_llm_gate.py`
- [X] T040 [US4] Viết contract: LLM metadata không có tool fields; `method=LLM` chỉ khi stage succeeded trong `tests/contract/test_f005_llm_contract.py`
- [X] T041 [US4] Hiện thực `llm.fake-structured.v1` và `llm.openai-compatible.v1` (httpx, JSON object, no SDK) trong `src/data_platform/layer1/infrastructure/llm/fake.py` và `src/data_platform/layer1/infrastructure/llm/openai_compatible.py`
- [X] T042 [US4] Hiện thực prompt assemble (masked refs only) + validate/repair trong `src/data_platform/layer1/application/use_cases/execute_classification.py` và template version `prompt-classify-f005.v1` tại `src/data_platform/layer1/infrastructure/llm/prompt_classify_f005_v1.py`
- [X] T043 [US4] Wire fake adapter mặc định test/demo FULL trong `src/data_platform/bootstrap.py`
- [X] T044 [US4] Viết E2E FULL fake Fixture A AC-018–AC-022, AC-025–AC-027 trong `tests/e2e/test_f005_llm.py`

**Checkpoint**: Structured proposal; invalid không được lưu; LLM không tool.

---

## Phase 7: User Story 5 — Confidence, evidence và conflict theo claim (Priority: P1)

**Goal**: Breakdown 0.30/0.25/0.25/0.20; cap 0.49; HIGH vs verified; safety thắng LLM Public.

**Independent Test**: Fixture A đồng thuận vs F vs G vs H; không cần F006.

- [X] T045 [P] [US5] Viết confidence formula, missing-component=0, no-evidence cap, boundary 0.60/0.85 trong `tests/unit/layer1/test_f005_confidence.py`
- [X] T046 [P] [US5] Viết conflict tests verified Finance vs HR, asset vs field sensitivity, two-docs trong `tests/unit/layer1/test_f005_conflict.py`
- [X] T047 [US5] Viết integration Fixture F không overwrite verified; Fixture H BLOCKED trong `tests/integration/layer1/test_f005_conflict_safety.py`
- [X] T048 [US5] Hiện thực confidence + cap trong `src/data_platform/layer1/domain/confidence.py`
- [X] T049 [US5] Hiện thực ConflictReport + verified-immutable trong `src/data_platform/layer1/domain/conflict.py`
- [X] T050 [US5] Gắn ensemble claims vào execute pipeline trong `src/data_platform/layer1/application/use_cases/execute_classification.py`
- [X] T051 [US5] Viết E2E A/F/G/H AC-015, AC-028–AC-030, AC-036 trong `tests/e2e/test_f005_confidence_conflict.py`

**Checkpoint**: Claim-level explainable; verified không bị ghi đè.

---

## Phase 8: User Story 6 — Fallback khi LLM không khả dụng (Priority: P1)

**Goal**: FULL khi LLM unavailable/timeout/invalid/policy-block giữ deterministic; không giả `method=LLM`.

**Independent Test**: Cắt LLM giữa FULL Fixture A; proposal rules+glossary còn; `degraded_execution=true`.

- [X] T052 [P] [US6] Viết unit tests skip LLM, invalid after repair, method NON_LLM/ENSEMBLE không ghi LLM trong `tests/unit/layer1/test_f005_llm_fallback.py`
- [X] T053 [US6] Viết integration FULL+disabled LLM → partial/degraded, OperationRun không failed nếu deterministic có trong `tests/integration/layer1/test_f005_llm_fallback.py`
- [X] T054 [US6] Hiện thực fallback + `llm_stage_status` trong `src/data_platform/layer1/application/use_cases/execute_classification.py` và `src/data_platform/layer1/domain/classification.py`
- [X] T055 [US6] Cancelled run + late LLM callback không SUCCEEDED trong `src/data_platform/layer1/workers/classify_asset_task.py` và `tests/integration/layer1/test_f005_cancel.py`
- [X] T056 [US6] Viết E2E FULL disabled AC-023–AC-024, AC-042–AC-043 trong `tests/e2e/test_f005_fallback.py`

**Checkpoint**: Demo không LLM vẫn ra proposal.

---

## Phase 9: User Story 7 — Routing recommendation sang F006 (Priority: P2 contract / P1 behavior)

**Goal**: Gắn `ClassificationRoute` trên proposal; không ReviewTask, không VERIFIED.

**Independent Test**: Đọc route trên A (provisional hoặc review), F (PENDING_REVIEW), G (NEEDS_MORE_CONTEXT), H (BLOCKED).

- [X] T057 [P] [US7] Viết routing threshold/HIGH-conflict/Restricted tests trong `tests/unit/layer1/test_f005_routing.py`
- [X] T058 [US7] Hiện thực router trong `src/data_platform/layer1/domain/routing.py` và persist trên AnnotationProposal trong `src/data_platform/layer1/application/use_cases/execute_classification.py`
- [X] T059 [US7] Contract: proposal `state` chỉ `PROPOSED`|`BLOCKED`; route enum đóng; không human-decision fields trong `tests/contract/test_f005_routing_contract.py`
- [X] T060 [US7] Viết E2E route fixtures A/F/G/H AC-031–AC-035, AC-049–AC-054 trong `tests/e2e/test_f005_routing.py`

**Checkpoint**: F006 có thể consume route; F005 không approve.

---

## Phase 10: Polish & Cross-Cutting Validation

**Purpose**: Architecture, eval bốn mode, demo commands, acceptance report. Không harden
timeout/IAM/TLS/dashboard.

- [ ] T061 [P] Mở rộng architecture tests: domain không import httpx/FastAPI/SQLAlchemy; không LangChain; LLM chỉ sau port; 0 tool allowlist trong `tests/architecture/test_boundaries.py`
- [ ] T062 [P] Focused invariants: secret không vào log/proposal/task payload; prompt-injection không đổi schema; tenant concealment trong `tests/security/test_f005_core_invariants.py`
- [ ] T063 [P] Idempotency concurrent cùng key → one effective run trong `tests/integration/layer1/test_f005_idempotency.py`
- [ ] T064 Thêm `f005-fixtures`, `f005-demo --mode …` và `f005-eval` vào `scripts/dev.py` theo `specs/006-semantic-metadata-classification/quickstart.md`
- [ ] T065 [P] Cập nhật boundary F005 (proposal only, bốn mode) trong `README.md`
- [ ] T066 Chạy format/lint/type/unit/contract/integration/security/architecture/E2E tới khi gates xanh trong `src/`, `tests/` và `scripts/`
- [ ] T067 Chạy quickstart bốn mode + gold A/F/G/H và ghi eval/trace tại `artifacts/f005/acceptance-report.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T001–T003 song song.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1; chặn mọi user story.
- **US1 RULE_ONLY**: Phụ thuộc Foundational; MVP.
- **US2 Glossary**: Cần US1 persist proposal; matcher domain có thể code song song sau Foundational.
- **US3 Context**: Cần US1/US2 claims để gắn EvidenceLink; E2E cần F004 package.
- **US4 LLM**: Cần pipeline US1–US3 để assemble prompt.
- **US5 Confidence/conflict**: Cần signals từ US1–US4; formula domain song song sau Foundational.
- **US6 Fallback**: Cần US4 stage hooks.
- **US7 Routing**: Cần US5 confidence/conflict.
- **Phase 10 — Polish**: P1 tối thiểu US1–US7.

### User Story Dependency Graph

```text
Setup → Foundational → US1 (Rules) ─┬→ US2 (Glossary) → US3 (Context) → US4 (LLM)
                                    │                                      ├→ US6 (Fallback)
                                    └→ US5 (Confidence/conflict) ←─────────┤
                                              ↓                            │
                                           US7 (Route) ←───────────────────┘
                                              ↓
                                           Polish
```

### Within Each User Story

1. Viết tests, xác nhận fail.
2. Domain rules trước adapter/use case.
3. Use case trước API.
4. Independent story test trước checkpoint.

---

## Parallel Opportunities by Story

### Setup

```text
T001 version-matrix || T002 glossary snapshot || T003 gold expectations
```

### Foundational

```text
T005 legacy compatibility || T006 run-state tests || T007 contract artifacts
```

### US1

```text
T019 rule tests || T020 classify API contract tests
```

### US2 / US3

```text
T028 glossary unit tests || T033 context unit tests
```

### US4 / US5

```text
T038 llm output tests || T039 llm gate tests || T045 confidence tests || T046 conflict tests
```

### US6 / US7

```text
T052 fallback tests || T057 routing tests
```

---

## Implementation Strategy

### Fastest Demonstrable Product (MVP)

1. Setup + Foundational.
2. US1 — `RULE_ONLY` Fixture B (`customers` PII) hoặc A field rules.
3. **STOP AND VALIDATE**: RuleSignals deterministic, không `VERIFIED`.
4. US2 + US3 — Fixture A HR/Payroll với ContextPackage.
5. Đây là demo cốt lõi khóa luận (bảng tên vô nghĩa).

### P1 Completion

1. US5 confidence/conflict (F/G).
2. US4 fake LLM + US6 fallback.
3. US7 routing.
4. Fixture H secret block.

### Incremental

1. OpenAI-compatible adapter chỉ khi cần demo FULL thật.
2. Eval report bốn mode.
3. Không làm F006, OpenMetadata, glossary admin, UI, timeout matrix.

### Scope Guardrails

- Không tạo asset/context/run/glossary engine riêng.
- Không `VERIFIED`, ReviewTask, publish catalog.
- Không gọi MCP tool, REST business, raw DB ngoài input.
- Không đổi v1–v4 hay task v1/v2.
- Không LangChain/LangGraph/OpenAI SDK/RapidFuzz.
- Không environment rebuild, timeout hardening, IAM/TLS, dashboard.
- `REJECTED_PROPOSAL` không phải default — không task tuyên bố pass trừ khi policy pin sau.
