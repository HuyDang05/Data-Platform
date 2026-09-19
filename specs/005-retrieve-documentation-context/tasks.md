# Tasks: F004 — Retrieve Documentation Context

**Input**: Design documents from `specs/005-retrieve-documentation-context/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`  
**Scope choice**: Ưu tiên nghiệp vụ Index Document (F004A) và Retrieve Context (F004B). Không
tạo task môi trường, support runbook, OCR, embedding provider, timeout/retry matrix hay
security hardening ngoài tenant/ACL filter và untrusted-content-as-data.

**Tests**: Bắt buộc vì spec DoD yêu cầu parser/contract/integration/E2E, gold Hit@3/Precision@k
và traceability. Trong mỗi user story, test được đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì chạm file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có story label
- Mọi task có đường dẫn cụ thể

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Pin parser dependency và gold fixtures P1; không rebuild environment.

- [X] T001 Pin runtime `python-docx==1.2.0` trong `pyproject.toml` và `uv.lock` (FR-DOC-004)
- [X] T002 [P] Ghi parser/chunker/index/retrieval profile IDs, `python-docx==1.2.0` và API schema `4.0` trong `docs/version-matrix.md` (FR-INDEX-002, FR-RETRIEVE-007)
- [X] T003 [P] Tạo gold P1 documents, roles và expected locations trong `infra/fixtures/docs/README.md`, `infra/fixtures/docs/data-dictionary-payroll.docx`, `infra/fixtures/docs/return-policy-sop.pdf`, `infra/fixtures/docs/customer-360-srs.md` và `infra/fixtures/docs/gold-queries.json` (AC-001–AC-003, AC-010–AC-012)
- [X] T004 [P] Tạo negative fixtures encrypted PDF, prompt-injection markdown và restricted-document notes trong `infra/fixtures/docs/encrypted.pdf`, `infra/fixtures/docs/prompt-injection.md` và `infra/fixtures/docs/restricted.md` (AC-006, AC-009, AC-034)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: M06 domain/persistence, `INDEX_DOCUMENT` trên shared run, `/api/v4` shell và ports
chung cho F004A/F004B. Không tạo source/asset catalog mới.

**Critical**: Hoàn tất phase này trước mọi user story.

- [X] T005 Viết migration tests nâng từ populated F003 schema, kiểm tra `index_document` operation check, M06 tables, FTS `simple` và guarded downgrade trong `tests/integration/layer1/test_f004_migrations.py` (FR-CORE-002, FR-STATE-001)
- [X] T006 [P] Viết compatibility tests khóa `/api/v1`, `/api/v2`, `/api/v3` và task-v1 wire shape unchanged trong `tests/contract/test_f004_legacy_compatibility.py` (FR-CORE-002)
- [X] T007 [P] Viết domain tests cho DocumentIndex/DocumentVersion/chunk/snapshot states và `INDEXED` chỉ sau publish trong `tests/unit/layer1/test_f004_index_states.py` (FR-STATE-001, FR-CHUNK-004, FR-INDEX-005)
- [X] T008 [P] Viết contract artifact tests cho reviewed `/api/v4`, task-v2 reference-only, ContextPackage schema `4.0` và cấm classification fields trong `tests/contract/test_f004_contract_artifacts.py` (FR-CORE-003, FR-RETRIEVE-007, FR-CITE-001)
- [X] T009 Tạo migration `f004_0004_documentation_context` cho operation_type `index_document`, document_index, document_version, parsed_block, document_chunk, tsvector, index_snapshot, retrieval_run và context_package trong `migrations/layer1/versions/f004_0004_documentation_context.py` (FR-CORE-002)
- [X] T010 Thêm `OperationType.INDEX_DOCUMENT`, request fingerprint gồm asset/version/checksum/policy và F004 error catalog trong `src/data_platform/layer1/domain/operation.py` và `src/data_platform/layer1/contracts/errors.py` (FR-DOC-003, FR-STATE-003)
- [X] T011 Hiện thực DocumentIndex, DocumentVersion, IndexSnapshot, DocumentChunk identity/fingerprint và lifecycle enums trong `src/data_platform/layer1/domain/document_index.py` (FR-CHUNK-002–FR-CHUNK-004, FR-INDEX-005)
- [X] T012 Định nghĩa ports `document_content.py`, `document_parser.py`, `document_index_store.py` và `embedding_index.py` (disabled P1) trong `src/data_platform/layer1/application/ports/` (FR-DOC-001, FR-INDEX-002–FR-INDEX-003)
- [X] T013 Mở rộng ORM mappings M06 + GIN FTS trong `src/data_platform/layer1/infrastructure/db/models.py` và `src/data_platform/layer1/infrastructure/db/base.py` (FR-INDEX-001)
- [X] T014 Hiện thực index-store repository stubs: load document asset by tenant, persist version/chunks/snapshot pointers, không copy file bytes vào queue trong `src/data_platform/layer1/infrastructure/db/repository.py` (FR-DOC-001, FR-ACCESS-003)
- [X] T015 Tạo v4 contract primitives trong `src/data_platform/layer1/contracts/v4/common.py`, `src/data_platform/layer1/contracts/v4/index.py`, `src/data_platform/layer1/contracts/v4/context.py` và `src/data_platform/layer1/contracts/v4/__init__.py` (FR-RETRIEVE-007, FR-CITE-001)
- [X] T016 Tạo `/api/v4` router shell, mount song song v1–v3, không thay route cũ trong `src/data_platform/layer1/api/v4/router.py`, `src/data_platform/layer1/api/v4/__init__.py`, `src/data_platform/layer1/api/router.py` và `src/data_platform/bootstrap.py` (FR-CORE-002)
- [X] T017 Thêm worker `index_document_task.py` và dispatch `INDEX_DOCUMENT` mà không đổi `Layer1OperationTaskV1` trong `src/data_platform/layer1/workers/index_document_task.py`, `src/data_platform/layer1/workers/operation_task.py` và `src/data_platform/layer1/infrastructure/queue/publisher.py` (FR-CORE-001)
- [X] T018 Wire disabled embedding adapter `embedding.disabled.v1` tại `src/data_platform/bootstrap.py` (FR-INDEX-003, AC-017)
- [X] T019 Mở rộng `scripts/verify_contracts.py` để validate OpenAPI v4, task-v2 và `contracts/context-package.schema.json` đồng thời giữ regression v1–v3/task-v1 (FR-CORE-003)

**Checkpoint**: Schema/domain/v4 shell sẵn sàng; F000–F003 compatibility tests xanh.

---

## Phase 3: User Story 1 — Parse và index tài liệu doanh nghiệp (Priority: P1) 🎯 MVP / F004A

**Goal**: Index Document Asset F002 (PDF text, DOCX, Markdown/TXT) thành snapshot `INDEXED` với
chunk có cấu trúc và vị trí đúng định dạng.

**Independent Test**: Catalog/seeding Fixture A hoặc B rồi `POST /api/v4/documents/{id}/index`;
document `INDEXED`, có chunk, không cần F005 hay retrieve.

- [X] T020 [P] [US1] Viết PDF page-text, encrypted `PARSE_BLOCKED` và no-fake-page tests trong `tests/unit/layer1/test_f004_pdf_parser.py` (AC-002, AC-006, FR-PARSE-002, FR-PARSE-006)
- [X] T021 [P] [US1] Viết DOCX heading/table/header-preservation tests trong `tests/unit/layer1/test_f004_docx_parser.py` (AC-001, AC-004, FR-PARSE-003, FR-PARSE-005)
- [X] T022 [P] [US1] Viết Markdown heading hierarchy tests trong `tests/unit/layer1/test_f004_markdown_parser.py` (AC-003, FR-PARSE-003)
- [X] T023 [P] [US1] Viết structure-aware chunker tests (section/table split, overlap policy, stable fingerprint) trong `tests/unit/layer1/test_f004_chunking.py` (AC-004, FR-CHUNK-001, FR-CHUNK-003)
- [X] T024 [P] [US1] Viết v4 contract tests cho index start/poll/index-state và task-v2 no-payload trong `tests/contract/test_f004_index_api.py` (AC-001, FR-DOC-001)
- [X] T025 [US1] Viết parser/index integration tests cho fixtures A–C, invalid MIME/checksum, budget stop và prompt-injection stored as data trong `tests/integration/layer1/test_f004_indexing.py` (AC-001–AC-009, FR-DOC-003, FR-PARSE-008)
- [X] T026 [US1] Hiện thực PDF/DOCX/Markdown adapters trong `src/data_platform/layer1/infrastructure/parsers/pdf.py`, `src/data_platform/layer1/infrastructure/parsers/docx.py`, `src/data_platform/layer1/infrastructure/parsers/markdown.py` và `src/data_platform/layer1/infrastructure/parsers/__init__.py` (FR-PARSE-001–FR-PARSE-006)
- [X] T027 [US1] Hiện thực content loader qua object-store reference + checksum verify trong `src/data_platform/layer1/application/ports/document_content.py` và adapter infrastructure tương ứng (FR-DOC-001, FR-DOC-003)
- [X] T028 [US1] Hiện thực `StructureAwareChunker` trong `src/data_platform/layer1/domain/chunking.py` (FR-CHUNK-001–FR-CHUNK-003)
- [X] T029 [US1] Hiện thực start-index use case (validate asset/MIME/ACL, idempotency key, enqueue task-v2) trong `src/data_platform/layer1/application/use_cases/start_index_document.py` (FR-DOC-001–FR-DOC-003)
- [X] T030 [US1] Hiện thực execute-index: parse → chunk → FTS write → atomic publish hoặc fail cụ thể trong `src/data_platform/layer1/application/use_cases/execute_index_document.py` và `src/data_platform/layer1/workers/index_document_task.py` (FR-INDEX-001, FR-INDEX-005, AC-005–AC-008)
- [X] T031 [US1] Hiện thực v4 index endpoints trong `src/data_platform/layer1/api/v4/index.py` (AC-001, FR-STATE-001)
- [X] T032 [US1] Seeder gắn fixtures A–C vào Document Assets F002 hiện có (không register source mới) trong `scripts/dev.py` (FR-DOC-001)
- [X] T033 [US1] Viết E2E F004A index A/B/C → `INDEXED` trong `tests/e2e/test_f004_index_documents.py` (AC-001–AC-003, SC-009)

**Checkpoint**: F004A demo được độc lập; Fixture A heading/table và Fixture B page citation raw chunks có mặt.

---

## Phase 4: User Story 2 — Truy xuất context cho canonical DataAsset (Priority: P1) / F004B

**Goal**: Từ asset ID/version (+ query) trả ContextPackage ranked evidence, lexical-only P1,
không classification.

**Independent Test**: Corpus A–C đã index; retrieve `ma_nv` trên `tbl_24`; không cần F005.

- [X] T034 [P] [US2] Viết query-derivation/expansion tests (≤20 terms, keep exact identifiers, no secrets) trong `tests/unit/layer1/test_f004_query_expansion.py` (AC-014, FR-RETRIEVE-002–FR-RETRIEVE-003)
- [X] T035 [P] [US2] Viết ranking/diversity/min_score/fusion-lexical tests trong `tests/unit/layer1/test_f004_ranking.py` (AC-015–AC-018, FR-RETRIEVE-004–FR-RETRIEVE-006)
- [X] T036 [P] [US2] Viết v4 retrieve/get-package contract tests, cấm classification fields trong `tests/contract/test_f004_retrieve_api.py` (AC-016, FR-CORE-003, FR-RETRIEVE-007)
- [X] T037 [US2] Viết FTS retrieval integration cho `ma_nv`, FQN, “điều kiện đổi trả”, lexical-only warning trong `tests/integration/layer1/test_f004_retrieval.py` (AC-010–AC-012, AC-017)
- [X] T038 [US2] Hiện thực RetrievalQuery/expansion/fingerprint trong `src/data_platform/layer1/domain/retrieval.py` (FR-RETRIEVE-001–FR-RETRIEVE-003)
- [X] T039 [US2] Hiện thực lexical search + exact-term match + diversity/top-k trong repository/index reader `src/data_platform/layer1/infrastructure/db/repository.py` (FR-INDEX-001, FR-RETRIEVE-005)
- [X] T040 [US2] Hiện thực `retrieve_context` use case (sync persist RetrievalRun + ContextPackage) trong `src/data_platform/layer1/application/use_cases/retrieve_context.py` (FR-RETRIEVE-007, AC-016–AC-018)
- [X] T041 [US2] Hiện thực `POST /api/v4/context/retrieve` và get package trong `src/data_platform/layer1/api/v4/context.py` (FR-RETRIEVE-001)
- [X] T042 [US2] Viết E2E F004B gold queries 1–2, 4 và lexical-only warning trong `tests/e2e/test_f004_retrieve_context.py` (AC-010–AC-012, AC-017, SC-003–SC-004)

**Checkpoint**: Demo retrieve `ma_nv` trả evidence; `retrieval_method=LEXICAL_ONLY`.

---

## Phase 5: User Story 3 — Evidence có citation kiểm chứng được (Priority: P1)

**Goal**: Mỗi evidence resolve đúng document version + location theo định dạng; không page giả.

**Independent Test**: Lấy ContextPackage gold rồi verify citation checksum/location; không cần classifier.

- [X] T043 [P] [US3] Viết citation resolve/invalid-checksum/no-fake-page tests trong `tests/unit/layer1/test_f004_citation.py` (AC-019–AC-024, FR-CITE-002–FR-CITE-004)
- [X] T044 [US3] Viết integration resolve PDF page, DOCX heading/table, Markdown heading, duplicate-text dual provenance trong `tests/integration/layer1/test_f004_citations.py` (AC-019–AC-023)
- [X] T045 [US3] Hiện thực location discriminators và checksum verify trong `src/data_platform/layer1/domain/citation.py` (FR-CITE-001–FR-CITE-003)
- [X] T046 [US3] Gắn EvidenceReference builder vào retrieve use case, excerpt bounded, không rewrite nguồn trong `src/data_platform/layer1/application/use_cases/retrieve_context.py` (FR-CITE-004)
- [X] T047 [US3] Mở rộng E2E citation assertions trong `tests/e2e/test_f004_retrieve_context.py` (SC-002)

**Checkpoint**: 100% gold P1 citations resolve được.

---

## Phase 6: User Story 4 — Không bịa context khi không tìm thấy (Priority: P1)

**Goal**: Query không đủ `min_score` trả `NO_RESULT` / `CONTEXT_NOT_FOUND` / evidence rỗng.

**Independent Test**: Query `warehouse_temperature_quantum_code` trên corpus đã index.

- [ ] T048 [P] [US4] Viết unit tests không hạ threshold, không fill top-k bằng chunk yếu, score = 0.45 vẫn pass trong `tests/unit/layer1/test_f004_no_result.py` (AC-025–AC-026, FR-RETRIEVE-006)
- [ ] T049 [US4] Viết contract/integration no-result package (empty evidence, no generated text) trong `tests/contract/test_f004_no_result_api.py` và `tests/integration/layer1/test_f004_no_result.py` (AC-025, FR-CITE-004)
- [ ] T050 [US4] Hiện thực `NO_RESULT` mapping trong `src/data_platform/layer1/domain/retrieval.py` và `src/data_platform/layer1/application/use_cases/retrieve_context.py` (FR-STATE-002)
- [ ] T051 [US4] Thêm gold query 5 vào `tests/e2e/test_f004_retrieve_context.py` (SC-007)

**Checkpoint**: No-result không bao giờ bịa citation.

---

## Phase 7: User Story 5 — Versioning và idempotent indexing (Priority: P2) / F004A

**Goal**: Same checksum+policy không duplicate; publish nguyên vẹn; fail reindex giữ last-known-good.

**Independent Test**: Index A hai lần; đổi bytes rồi index; fail lần 3; so version/chunk/snapshot.

- [ ] T052 [P] [US5] Viết unit tests fingerprint reuse và filename-change-same-checksum trong `tests/unit/layer1/test_f004_index_idempotency.py` (AC-027, AC-033, FR-CHUNK-003, FR-INDEX-004)
- [ ] T053 [US5] Viết integration concurrent index, atomic publish, superseded-after-publish, failed reindex giữ current trong `tests/integration/layer1/test_f004_index_versioning.py` (AC-028–AC-032, FR-INDEX-005)
- [ ] T054 [US5] Hiện thực artifact reuse và one-effective-run trong `src/data_platform/layer1/application/use_cases/start_index_document.py` và `src/data_platform/layer1/infrastructure/db/repository.py` (AC-027–AC-028)
- [ ] T055 [US5] Hiện thực publish transaction + SUPERSEDED chỉ sau commit trong `src/data_platform/layer1/application/use_cases/execute_index_document.py` (AC-030–AC-032)
- [ ] T056 [US5] Viết E2E rerun/version/fail-reindex trong `tests/e2e/test_f004_index_versioning.py` (SC-001, SC-006)

**Checkpoint**: P2 versioning đủ cho catalog bền; demo P1 một version vẫn đứng nếu chưa làm phase này.

---

## Phase 8: User Story 6 — Chỉ trả context principal được phép đọc (Priority: P1)

**Goal**: Filter chunk trước khi trả package; tenant concealment; `ACCESS_FILTERED` ≠ system error.

**Independent Test**: Restricted fixture + unauthorized principal; tenant B ID.

- [ ] T057 [P] [US6] Viết unit tests filter-before-return và ACCESS_FILTERED vs FAILED trong `tests/unit/layer1/test_f004_access_filter.py` (AC-034–AC-035, FR-ACCESS-001–FR-ACCESS-002)
- [ ] T058 [US6] Viết tenant concealment tests (index/retrieve/get package) trong `tests/security/test_f004_tenant_isolation.py` (AC-036, FR-ACCESS-003)
- [ ] T059 [US6] Hiện thực AccessDecision trước assemble ContextPackage trong `src/data_platform/layer1/application/use_cases/retrieve_context.py` (FR-ACCESS-002)
- [ ] T060 [US6] Đảm bảo index/get endpoints dùng tenant scope hiện có, không lộ existence chéo tenant trong `src/data_platform/layer1/api/v4/index.py` và `src/data_platform/layer1/api/v4/context.py` (AC-036)
- [ ] T061 [US6] Thêm gold query 6 (restricted) vào `tests/e2e/test_f004_retrieve_context.py` (SC-005)

**Checkpoint**: 0 unauthorized chunk trong ContextPackage.

---

## Phase 9: Polish & Cross-Cutting Validation

**Purpose**: Architecture, eval gold, demo commands, acceptance report. Không thêm hardening/
environment/support ngoài invariant trực tiếp.

- [ ] T062 [P] Mở rộng architecture tests: parsers/FTS ở infrastructure, domain không import `pypdf`/`docx`, không embedding/LLM client, không classification port trong `tests/architecture/test_boundaries.py` (FR-CORE-003, FR-PARSE-008)
- [ ] T063 [P] Focused invariants: untrusted prompt-injection không đổi policy, logs không chứa raw chunk/secret trong `tests/security/test_f004_core_invariants.py` (AC-009, FR-PARSE-008)
- [ ] T064 Thêm `f004-fixtures`, `f004-demo --flow index|retrieve` và `f004-eval --gold p1` vào `scripts/dev.py` theo `specs/005-retrieve-documentation-context/quickstart.md` (SC-003–SC-004, SC-009)
- [ ] T065 [P] Cập nhật boundary F004 (evidence only, P1 formats) trong `README.md` (SC-010)
- [ ] T066 Chạy format/lint/type/unit/contract/integration/security/architecture/E2E tới khi gates xanh trong `src/`, `tests/` và `scripts/` (DoD)
- [ ] T067 Chạy quickstart F004A rồi F004B và ghi Hit@3/Precision@k + requirement trace tại `artifacts/f004/acceptance-report.md` (SC-001–SC-010)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T002–T004 song song với T001.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1; chặn mọi user story.
- **US1 (F004A)**: Phụ thuộc Foundational; không cần retrieve.
- **US2 (F004B)**: Cần snapshot từ US1 cho E2E; domain ranking có thể code song song sau Foundational.
- **US3**: Phụ thuộc US1 locations + US2 EvidenceReference.
- **US4**: Phụ thuộc US2 ranking/min_score.
- **US5**: Phụ thuộc US1 publish path; có thể làm sau MVP.
- **US6**: Phụ thuộc US2 assemble package; nên có trước demo đa tenant/restricted.
- **Phase 9 — Polish**: Phụ thuộc stories trong release (P1 tối thiểu US1–US4 + US6).

### User Story Dependency Graph

```text
Setup → Foundational → US1 (Index) ─┬→ US2 (Retrieve) ─┬→ US3 (Citation)
                                    │                  ├→ US4 (No-result)
                                    │                  └→ US6 (ACL filter)
                                    └→ US5 (Versioning, P2)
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
T002 version-matrix || T003 gold docs || T004 negative fixtures
```

### Foundational

```text
T006 legacy compatibility || T007 state tests || T008 contract artifacts
```

### US1

```text
T020 PDF tests || T021 DOCX tests || T022 Markdown tests || T023 chunker tests || T024 index API tests
```

### US2

```text
T034 expansion tests || T035 ranking tests || T036 retrieve contract tests
```

### US3 / US4 / US6

```text
T043 citation tests || T048 no-result tests || T057 access-filter tests
```

---

## Implementation Strategy

### Fastest Demonstrable Product (MVP)

1. Setup + Foundational.
2. US1 — index Fixture A (DOCX Data Dictionary) → `INDEXED`.
3. **STOP AND VALIDATE**: chunks có heading/table, không page giả.
4. US2 — retrieve `ma_nv` → ContextPackage.
5. Đây là demo cốt lõi khóa luận.

### P1 Completion

1. US3 citations PDF/DOCX/MD.
2. US4 no-result.
3. US6 ACL/tenant filter.
4. Demo gold queries 1, 2, 5, 6.

### Incremental

1. US5 idempotent/atomic versioning.
2. Polish eval report.
3. Không làm OCR, OpenAPI index (P2), embedding, UI, OpenMetadata.

### Scope Guardrails

- Không tạo source/file/run/asset catalog riêng.
- Không classification/LLM answer/summary.
- Không đổi v1/v2/v3 hay task-v1.
- Không Docling/Tika/LangChain/pgvector/OCR trong P1.
- Không environment rebuild, timeout hardening, IAM/TLS, dashboard.
- AC-013 OpenAPI retrieval là P2 — không có task tuyên bố pass.
