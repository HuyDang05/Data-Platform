---

description: "Dependency-ordered implementation tasks for F001 PostgreSQL source registration and discovery"
---

# Tasks: F001 — Register and Discover PostgreSQL CRM Source

**Input**: Design documents from `/specs/002-register-postgresql-source/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`

**Tests**: Có test task vì F001 yêu cầu automated verification và Constitution bắt buộc traceability từ acceptance criteria. Chỉ giữ test bảo vệ nghiệp vụ, public contract, persistence, tenant/credential/read-only invariants và vertical flow.

**Organization**: Task được nhóm theo user story. Mỗi mô tả có AC/FR liên quan và đường dẫn file cụ thể để có thể giao trực tiếp cho implementation agent.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể thực hiện song song sau khi dependency phase/task trước đã hoàn tất vì không sửa cùng file.
- **[Story]**: User story được task phục vụ (`[US1]` đến `[US8]`).
- Setup, Foundational và Polish không dùng story label.

## Phase 1: Setup (Shared Structure)

**Purpose**: Tạo đúng namespace Layer 1 và test structure, không dựng lại runtime/môi trường đã thuộc F000.

- [X] T001 Tạo package skeleton và `__init__.py` cho `src/data_platform/layer1/domain/`, `src/data_platform/layer1/application/ports/`, `src/data_platform/layer1/application/use_cases/`, `src/data_platform/layer1/contracts/`, `src/data_platform/layer1/infrastructure/db/`, `src/data_platform/layer1/infrastructure/postgres/`, `src/data_platform/layer1/infrastructure/queue/`, `src/data_platform/layer1/api/` và `src/data_platform/layer1/workers/`
- [X] T002 [P] Tạo test package skeleton và shared Layer 1 factories trong `tests/unit/layer1/__init__.py`, `tests/integration/layer1/__init__.py` và `tests/integration/layer1/support.py`
- [X] T003 [P] Khởi tạo migration namespace riêng với version table `public.alembic_version_layer1` trong `alembic-layer1.ini`, `migrations/layer1/env.py` và `migrations/layer1/script.py.mako`
- [X] T004 [P] Mở rộng contract verifier để đọc reviewed F001 OpenAPI và operation message schema mà không làm đổi kiểm tra F000 trong `scripts/verify_contracts.py`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Định nghĩa domain, contract và persistence primitives dùng chung cho mọi story.

**⚠️ CRITICAL**: Hoàn thành phase này trước khi bắt đầu bất kỳ user story nào.

- [X] T005 Tách neutral tenant/actor/correlation access context để Foundation và Layer 1 cùng dùng mà không tạo import ngược trong `src/data_platform/shared/contracts/access.py` và `src/data_platform/shared/contracts/__init__.py` (FR-028)
- [X] T006 [P] Định nghĩa stable F001 error codes và safe application exceptions trong `src/data_platform/layer1/contracts/errors.py` (FR-030)
- [X] T007 [P] Định nghĩa `RegisteredSource`, immutable `SourceConfiguration`, lifecycle/health enums, endpoint canonicalization và source transition rules trong `src/data_platform/layer1/domain/source.py` (FR-001–FR-003, FR-007–FR-008)
- [X] T008 [P] Định nghĩa immutable `DiscoveryScope`, closed scope rule, case-sensitive glob và deny-overrides-allow evaluator trong `src/data_platform/layer1/domain/scope.py` (FR-009–FR-010)
- [X] T009 [P] Định nghĩa `OperationRequest`, `OperationRun`, state machine, pinned-input fingerprint và terminal transition rules trong `src/data_platform/layer1/domain/operation.py` (FR-006, FR-012–FR-016)
- [X] T010 [P] Định nghĩa technical observation, canonical asset/field/relationship, stable identity, version và diff value objects trong `src/data_platform/layer1/domain/metadata.py` (FR-017–FR-026)
- [X] T011 [P] Định nghĩa framework-free ports cho catalog repository, PostgreSQL connector, credential resolver, operation publisher và audit trong `src/data_platform/layer1/application/ports/catalog.py`, `src/data_platform/layer1/application/ports/connector.py`, `src/data_platform/layer1/application/ports/credentials.py`, `src/data_platform/layer1/application/ports/operation_publisher.py` và `src/data_platform/layer1/application/ports/audit.py`
- [X] T012 [P] Tạo closed Pydantic v1 HTTP/message models khớp reviewed contracts trong `src/data_platform/layer1/contracts/sources.py`, `src/data_platform/layer1/contracts/operations.py` và `src/data_platform/layer1/contracts/assets.py` (FR-004, FR-006, FR-012–FR-013, FR-020, FR-027–FR-030)
- [X] T013 Ánh xạ bảy table tenant-scoped và constraints của data model vào SQLAlchemy trong `src/data_platform/layer1/infrastructure/db/base.py` và `src/data_platform/layer1/infrastructure/db/models.py` (FR-002, FR-013–FR-016, FR-020–FR-026, FR-028)
- [X] T014 Tạo revision `f001_0001` cho schema `layer1_catalog`, composite tenant foreign keys, uniqueness và partial active-run index trong `migrations/layer1/versions/f001_0001_source_catalog.py` (FR-003, FR-014, FR-023, FR-028)
- [X] T015 Tạo tenant-scoped transaction/UoW primitives, row locks và model mappers dùng chung trong `src/data_platform/layer1/infrastructure/db/repository.py` (FR-015, FR-028)
- [X] T016 [P] Mở rộng architecture gate để cấm Layer 1 domain/application phụ thuộc FastAPI, SQLAlchemy, psycopg, Celery hoặc Foundation internals trong `scripts/check_architecture.py` và `tests/architecture/test_boundaries.py`
- [X] T017 [P] Viết migration upgrade/head/isolation integration tests cho namespace Layer 1 trong `tests/integration/layer1/test_migrations.py` (FR-028)

**Checkpoint**: Domain, contracts và operational schema đã sẵn sàng; các user story có thể triển khai theo dependency graph bên dưới.

---

## Phase 3: User Story 1 — Đăng ký và xem nguồn PostgreSQL (Priority: P1) 🎯 Earliest MVP

**Goal**: Đăng ký source, config v1 và scope v1 atomically; đọc list/detail trong đúng tenant mà không lưu/trả plaintext secret.

**Independent Test**: Gửi registration hợp lệ rồi đọc list/detail; xác nhận `DRAFT/UNKNOWN`, versions bằng 1, duplicate/invalid/secret input không tạo partial source và cross-tenant lookup trả not found.

### Tests for User Story 1

- [X] T018 [P] [US1] Viết trước unit tests cho source validation, normalized name, logical endpoint, initial state và atomic registration input trong `tests/unit/layer1/test_source.py` (AC-001–AC-003; FR-001–FR-003, FR-005)
- [X] T019 [P] [US1] Viết trước contract tests cho `POST/GET /api/v1/sources` và `GET /api/v1/sources/{source_id}` trong `tests/contract/test_f001_source_api_contract.py` (AC-001–AC-004; FR-001–FR-005)

### Implementation for User Story 1

- [X] T020 [US1] Implement register transaction tạo source + configuration v1 + scope v1 và map validation/conflict errors trong `src/data_platform/layer1/application/use_cases/register_source.py` (AC-001–AC-003; FR-001–FR-003, FR-005)
- [X] T021 [US1] Implement repository methods cho atomic registration, duplicate boundaries và tenant-scoped source list/detail trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-001–AC-004; FR-001–FR-004, FR-028)
- [X] T022 [US1] Implement source list/detail query handlers gồm lifecycle, health, current versions và latest run pointers trong `src/data_platform/layer1/application/use_cases/queries.py` (AC-004; FR-004, FR-028)
- [X] T023 [US1] Implement source register/list/detail routes, access dependency và safe error mapping rồi mount router tại composition root trong `src/data_platform/layer1/api/router.py` và `src/data_platform/bootstrap.py` (AC-001–AC-004; FR-001–FR-005, FR-028–FR-029)
- [X] T024 [US1] Hoàn thiện PostgreSQL integration tests cho success, invalid input, same-tenant duplicate và rollback không tạo partial source trong `tests/integration/layer1/test_source_registry.py` (AC-001–AC-003; SC-002)
- [X] T025 [US1] Hoàn thiện security tests cho nested plaintext secret rejection và cross-tenant source concealment trong `tests/security/test_f001_source_security.py` (AC-002, AC-004; FR-005, FR-028–FR-029; SC-012–SC-013)

**Checkpoint**: US1 chạy độc lập, tạo và đọc source registry nhưng chưa yêu cầu kết nối CRM.

---

## Phase 4: User Story 2 — Kiểm tra kết nối nguồn (Priority: P1)

**Goal**: Chạy connection test bất đồng bộ bằng credential reference, cập nhật source gate theo đúng config version và giữ nguyên lịch sử/snapshot khi retest lỗi.

**Independent Test**: Với source `DRAFT`, chạy test bằng credential hợp lệ, sai và thiếu quyền; quan sát run states/error codes, `ACTIVE/HEALTHY` hoặc health thất bại, stale config completion không mở discovery.

### Tests for User Story 2

- [X] T026 [P] [US2] Viết trước unit tests cho run state machine, source health transition, configuration version reset và stale completion trong `tests/unit/layer1/test_connection_gate.py` (AC-005–AC-007, AC-012; FR-006–FR-008, FR-011, FR-015)
- [X] T027 [P] [US2] Viết trước PostgreSQL adapter tests cho valid credential, authentication failure, permission failure và database identity trong `tests/integration/layer1/test_postgres_connection.py` (AC-005–AC-007; FR-006–FR-007, FR-029–FR-030; SC-003)

### Implementation for User Story 2

- [X] T028 [P] [US2] Implement allowlisted `local://crm-demo` runtime credential resolver với safe unresolved-reference error trong `src/data_platform/layer1/infrastructure/postgres/credentials.py` (AC-005–AC-007; FR-006, FR-029)
- [X] T029 [US2] Implement bounded PostgreSQL connection test chỉ kiểm tra database/catalog/scope privilege và map auth/permission/dependency errors trong `src/data_platform/layer1/infrastructure/postgres/connector.py` (AC-005–AC-007; FR-006–FR-007, FR-029–FR-030)
- [X] T030 [US2] Implement immutable configuration-version update và reset source về `DRAFT/UNKNOWN` trong `src/data_platform/layer1/application/use_cases/update_source.py` (AC-012; FR-008, FR-011)
- [X] T031 [US2] Implement connection-test submission với pinned current config, idempotency boundary, 30-second deadline và durable run-before-publish trong `src/data_platform/layer1/application/use_cases/start_operation.py` (AC-005–AC-007; FR-006–FR-008, FR-013–FR-015, FR-030)
- [X] T032 [US2] Implement operation create/claim/CAS/complete/fail và current-versus-stale connection completion methods trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-005–AC-007; FR-006–FR-008, FR-015)
- [X] T033 [P] [US2] Implement reference-only Celery message publisher khớp `operation-task.schema.json` trong `src/data_platform/layer1/infrastructure/queue/publisher.py` (AC-005; FR-006, FR-013, FR-029)
- [X] T034 [US2] Implement connection-test worker dispatch, runtime credential resolution, bounded transient retry và terminal no-op on redelivery trong `src/data_platform/layer1/workers/operation_task.py` (AC-005–AC-007; FR-006–FR-007, FR-015, FR-030)
- [X] T035 [US2] Implement `PUT /configuration`, `POST /connection-tests` và operation-run response mapping trong `src/data_platform/layer1/api/router.py` (AC-005–AC-007, AC-012; FR-006–FR-008, FR-028–FR-030)
- [X] T036 [US2] Hoàn thiện async connection lifecycle integration tests gồm successful activation, failed retest preserving assets và stale config completion trong `tests/integration/layer1/test_connection_workflow.py` (AC-005–AC-007, AC-012; SC-003–SC-004)
- [X] T037 [US2] Hoàn thiện secret/read-only tests chứng minh queue, DB, API, result và log không có credential/DSN và connector không write source trong `tests/security/test_f001_connector_security.py` (FR-029; SC-013)

**Checkpoint**: US2 có observable connection gate; chưa thu full technical metadata.

---

## Phase 5: User Story 3 — Cấu hình phạm vi discovery (Priority: P1)

**Goal**: Version hóa scope và chọn đúng table/view theo case-sensitive allow/deny rules với deny thắng allow.

**Independent Test**: Đánh giá các schema/object names gồm quoted/mixed-case, allow + deny và empty allow; cập nhật scope tạo version mới trong khi run đã pin vẫn đọc version cũ.

### Tests for User Story 3

- [X] T038 [P] [US3] Viết trước table-driven scope tests cho exact/glob/escape, case sensitivity, object type, deny precedence và empty allow trong `tests/unit/layer1/test_scope.py` (AC-008–AC-010; FR-009–FR-010)

### Implementation for User Story 3

- [X] T039 [US3] Implement scope validation, canonical fingerprint, immutable next-version command và pinned scope load trong `src/data_platform/layer1/application/use_cases/update_source.py` (AC-008–AC-010; FR-009–FR-010, FR-013)
- [X] T040 [US3] Implement scope version persistence và tenant-scoped current/pinned reads trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-010; FR-009, FR-013, FR-028)
- [X] T041 [US3] Implement `PUT /api/v1/sources/{source_id}/scope` route với `CONFIG_ERROR` cho invalid/empty allow trong `src/data_platform/layer1/api/router.py` (AC-009–AC-010; FR-009, FR-028)
- [X] T042 [US3] Hoàn thiện integration tests cho version increment, current-scope pointer và immutable pinned scope khi update đồng thời trong `tests/integration/layer1/test_scope_versions.py` (AC-008–AC-010; FR-009–FR-010, FR-013)

**Checkpoint**: US3 xác định chính xác business discovery boundary mà chưa cần catalog collection.

---

## Phase 6: User Story 4 — Khởi chạy và theo dõi discovery (Priority: P1)

**Goal**: Chỉ nhận discovery đủ điều kiện, trả run ID ngay, pin input versions và chống request/delivery trùng hoặc run cạnh tranh.

**Independent Test**: Submit discovery cho source eligible và ineligible; xác nhận response đến trước terminal state, run pin đúng versions, same key trả cùng run và request cạnh tranh trả active run.

### Tests for User Story 4

- [X] T043 [P] [US4] Viết trước unit tests cho discovery eligibility, request fingerprint, same-key conflict, active-run alias và legal transitions trong `tests/unit/layer1/test_discovery_operation.py` (AC-011–AC-014; FR-011–FR-015)
- [X] T044 [P] [US4] Viết trước contract tests cho `POST /discoveries`, `GET /operation-runs/{run_id}` và positive/negative operation-task messages trong `tests/contract/test_f001_operation_contract.py` (AC-011–AC-014; FR-012–FR-015, FR-028–FR-030)

### Implementation for User Story 4

- [X] T045 [US4] Implement discovery eligibility gate và submission pinning tenant/source/config/scope/idempotency/correlation trong `src/data_platform/layer1/application/use_cases/start_operation.py` (AC-011–AC-014; FR-011–FR-014)
- [X] T046 [US4] Implement `OperationRequest` alias, same-key fingerprint conflict và database-enforced one-active-discovery behavior trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-013–AC-014; FR-014)
- [X] T047 [US4] Implement exact-v1 message validation, checksum verification và duplicate worker claim/no-op behavior trong `src/data_platform/layer1/workers/operation_task.py` (AC-011, AC-013–AC-014; FR-013–FR-015)
- [X] T048 [US4] Implement `POST /api/v1/sources/{source_id}/discoveries` và tenant-scoped `GET /api/v1/operation-runs/{run_id}` trong `src/data_platform/layer1/api/router.py` (AC-011–AC-014; FR-011–FR-015, FR-028)
- [X] T049 [US4] Hoàn thiện integration/race tests cho async response, pinned versions, duplicate key, different-key competition và duplicate delivery trong `tests/integration/layer1/test_discovery_submission.py` (AC-011–AC-014; FR-011–FR-015; SC-004, SC-011)
- [X] T050 [US4] Hoàn thiện bounded workflow tests cho worker crash, deadline, retry exhaustion, permanent-error no-retry và invalid transition trong `tests/integration/layer1/test_operation_recovery.py` (FR-015, FR-030)

**Checkpoint**: Discovery orchestration hoạt động và quan sát được; canonical output được bổ sung ở US5.

---

## Phase 7: User Story 5 — Thu và chuẩn hóa technical metadata (Priority: P1)

**Goal**: Đọc PostgreSQL catalog trong pinned scope, chuẩn hóa đúng table/view, fields, PK/FK và công bố snapshot atomically.

**Independent Test**: Chạy discovery trên CRM v1 và so 100% với gold metadata; `audit_log` không thành asset, FK ngoài scope là `EXTERNAL`, failure ở collection/normalization/publish không đổi snapshot trước.

### Fixtures and Tests for User Story 5

- [X] T051 [P] [US5] Tạo idempotent synthetic CRM v1 schema và least-privilege metadata reader trong `infra/fixtures/crm/v1-schema.sql` (AC-015–AC-016; FR-017–FR-018, FR-029)
- [X] T052 [P] [US5] Tạo closed gold expectation cho tables/view, fields/types/nullability/order và PK/FK trong `infra/fixtures/crm/gold-metadata-v1.json` (AC-015–AC-016; SC-005–SC-006)
- [X] T053 [P] [US5] Viết trước normalization/gold unit tests cho identifier preservation, datatype families, composite key order và external FK trong `tests/unit/layer1/test_metadata_normalization.py` (AC-015–AC-016; FR-018–FR-022)
- [X] T054 [P] [US5] Viết trước adapter integration tests chứng minh ba catalog query chỉ đọc metadata, scope trước detail query và giữ composite FK ordinality trong `tests/integration/layer1/test_postgres_catalog.py` (AC-015–AC-016; FR-017–FR-019, FR-029)

### Implementation for User Story 5

- [X] T055 [US5] Implement one-transaction `REPEATABLE READ, READ ONLY` catalog collection cho relation inventory, scoped fields/types/comments/defaults và ordered PK/FK trong `src/data_platform/layer1/infrastructure/postgres/connector.py` (AC-015–AC-016; FR-017–FR-018, FR-029)
- [X] T056 [US5] Implement observation-to-canonical normalization, UUIDv5 asset identity, datatype mapping, semantic ordering và core fingerprint trong `src/data_platform/layer1/domain/metadata.py` (AC-015–AC-016; FR-019–FR-022)
- [X] T057 [US5] Implement atomic initial snapshot publication, resolved/external relationship linking và rollback-on-error transaction trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-015–AC-017; FR-019–FR-020, FR-025–FR-026)
- [X] T058 [US5] Implement discovery execution orchestration từ pinned load → privilege recheck → collection → normalization → atomic publish/fail trong `src/data_platform/layer1/application/use_cases/execute_operation.py` (AC-015–AC-017; FR-015–FR-019, FR-029–FR-030)
- [X] T059 [US5] Wire discovery handler vào Layer 1 worker và register task với existing Celery composition trong `src/data_platform/layer1/workers/operation_task.py` và `src/data_platform/foundation/infrastructure/queue/celery_app.py` (AC-015–AC-017; FR-012, FR-015–FR-017)
- [X] T060 [US5] Hoàn thiện gold catalog integration test cho exact asset count, denied object, view-without-PK, source/canonical types, PK/FK và provenance trong `tests/integration/layer1/test_discovery_catalog.py` (AC-015–AC-016; SC-005–SC-007)
- [X] T061 [US5] Hoàn thiện fault-injection integration tests tại collection, normalization và từng publish stage để chứng minh zero partial snapshot trong `tests/integration/layer1/test_atomic_publication.py` (AC-017; FR-015–FR-016, FR-026; SC-010)

**Checkpoint**: US1–US5 tạo được canonical data product bền vững; US6 làm kết quả đó đọc được qua public API.

---

## Phase 8: User Story 6 — Xem canonical assets (Priority: P1)

**Goal**: Liệt kê/lọc và xem canonical asset detail/version provenance trong đúng tenant.

**Independent Test**: Sau CRM discovery, lọc theo source/type rồi đọc table và view details; xác nhận identity, fields, PK/FK, fingerprint, current version/status và provenance; cross-tenant lookup trả not found.

### Tests for User Story 6

- [X] T062 [P] [US6] Viết trước contract tests cho asset list/detail/version endpoints, filters và closed canonical response trong `tests/contract/test_f001_asset_api_contract.py` (AC-018–AC-019; FR-020, FR-025, FR-027–FR-029)

### Implementation for User Story 6

- [X] T063 [US6] Implement tenant-scoped asset list/filter/detail/current-version/history repository queries trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-018–AC-019; FR-025, FR-027–FR-028)
- [X] T064 [US6] Implement canonical asset response mapping với fields, relationships, fingerprint, status và run/config/scope provenance trong `src/data_platform/layer1/application/use_cases/queries.py` (AC-018; FR-020, FR-025, FR-027)
- [X] T065 [US6] Implement `GET /api/v1/assets`, `GET /api/v1/assets/{asset_id}` và `GET /api/v1/assets/{asset_id}/versions` routes trong `src/data_platform/layer1/api/router.py` (AC-018–AC-019; FR-027–FR-029)
- [X] T066 [US6] Hoàn thiện integration/security tests cho filters, table/view details, provenance và cross-tenant asset/version concealment trong `tests/integration/layer1/test_asset_queries.py` và `tests/security/test_f001_asset_tenant.py` (AC-018–AC-019; SC-007, SC-012)

**Checkpoint**: US1–US6 là vertical product slice register → test → discover → view có thể demo end-to-end.

---

## Phase 9: User Story 7 — Rediscovery không đổi (Priority: P1)

**Goal**: Rediscovery schema không đổi giữ stable IDs/fingerprints, không tạo asset/version thừa nhưng vẫn ghi run provenance và last observation.

**Independent Test**: Discover hai lần với cùng semantic metadata nhưng thứ tự catalog khác; xác nhận 0 duplicate asset, 0 version mới, IDs/fingerprints giữ nguyên và second run có provenance riêng.

### Tests and Implementation for User Story 7

- [X] T067 [P] [US7] Viết trước property/table-driven tests cho fingerprint độc lập raw order, OID, comment/default/timestamp nhưng nhạy với core schema trong `tests/unit/layer1/test_metadata_fingerprint.py` (AC-020; FR-021–FR-023)
- [X] T068 [US7] Implement unchanged-candidate publication path chỉ cập nhật `last_observed_at`, `last_observed_run_id`, status và run summary mà không insert asset/version trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-020; FR-021–FR-023, FR-025)
- [X] T069 [US7] Hoàn thiện two-run integration test với shuffled observations và assert stable identity/fingerprint/version count/provenance trong `tests/integration/layer1/test_unchanged_rediscovery.py` (AC-020; SC-008)

**Checkpoint**: Repeated discovery an toàn cho lịch sử metadata và không tạo dữ liệu thừa.

---

## Phase 10: User Story 8 — Phát hiện schema drift tối thiểu (Priority: P2)

**Goal**: Tạo immutable version/diff khi schema đổi và đánh dấu object biến mất là `NOT_OBSERVED` mà không hard delete.

**Independent Test**: Apply `loyalty_tier`, rediscover và xác nhận một `FIELD_ADDED`; chạy A→B→A thành version 3; object vắng trong complete same-scope run thành `NOT_OBSERVED`, còn failed/scope-excluded run không đổi status.

### Tests and Implementation for User Story 8

- [X] T070 [P] [US8] Tạo deterministic drift fixture thêm `customer.loyalty_tier` trong `infra/fixtures/crm/v2-add-loyalty-tier.sql` (AC-021; SC-009)
- [X] T071 [P] [US8] Viết trước unit tests cho six structured diff types, rename-as-remove/add và table↔view change trong `tests/unit/layer1/test_metadata_diff.py` (AC-021; FR-023–FR-024)
- [X] T072 [US8] Implement adjacent-version structured diff generation trong `src/data_platform/layer1/domain/metadata.py` (AC-021; FR-023–FR-024)
- [X] T073 [US8] Implement changed-candidate next-version/A→B→A publication và complete-same-scope `NOT_OBSERVED`/reactivation rules trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-021–AC-022; FR-023–FR-026)
- [X] T074 [US8] Hoàn thiện drift/A→B→A integration tests cho stable asset ID, exact version/diff/provenance counts trong `tests/integration/layer1/test_schema_drift.py` (AC-021; SC-009)
- [X] T075 [US8] Hoàn thiện missing-object tests chứng minh complete same-scope run mark `NOT_OBSERVED`, later observation reactivate và failed/scope-excluded run giữ status/history trong `tests/integration/layer1/test_missing_assets.py` (AC-017, AC-022; FR-026; SC-010)

**Checkpoint**: Toàn bộ US1–US8 và AC-001–AC-022 có implementation/test evidence.

---

## Phase 11: Polish & Vertical Verification

**Purpose**: Ghép lát cắt thành product output có thể chạy/kiểm chứng; không mở rộng sang vận hành hay hardening ngoài phạm vi.

- [X] T076 [P] Thêm các command `crm-fixture`, `source-register`, `source-test`, `source-discover`, `asset-list`, `asset-show`, `asset-versions` và scenario dispatcher F001 trong `scripts/dev.py`
- [X] T077 Tạo vertical E2E test register → test → discover → view → unchanged → drift và đo các SC business assertions trong `tests/integration/layer1/test_f001_end_to_end.py` (AC-001–AC-022; SC-001–SC-011)
- [X] T078 [P] Thêm aggregate contract/security scenarios cho reviewed OpenAPI/message, secret canary, tenant concealment và read-only transaction trong `tests/contract/test_f001_reviewed_contracts.py` và `tests/security/test_f001_invariants.py` (FR-028–FR-030; SC-012–SC-013)
- [X] T079 Chạy contract, Ruff, mypy, architecture, unit, integration, security và quickstart commands; sửa sai lệch F001 rồi cập nhật verified command/evidence notes trong `specs/002-register-postgresql-source/quickstart.md`

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T002–T004 có thể chạy song song sau khi repo path được xác nhận.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1 và chặn toàn bộ user stories.
- **US1**: Phụ thuộc Foundational; là earliest registry MVP.
- **US2**: Phụ thuộc US1 vì cần source/config hiện hữu.
- **US3**: Phụ thuộc US1; có thể chạy song song với US2.
- **US4**: Phụ thuộc US2 + US3 vì discovery cần current-config connection gate và pinned scope.
- **US5**: Phụ thuộc US4 vì worker phải có durable run để công bố metadata.
- **US6**: Phụ thuộc US5 vì cần canonical snapshot để query; hoàn tất phase này tạo vertical product slice đầu tiên.
- **US7**: Phụ thuộc US5; có thể chạy song song với US6.
- **US8**: Phụ thuộc US5 + US7 để dùng stable identity/fingerprint và version publication semantics.
- **Polish**: Phụ thuộc mọi story được chọn cho release/demo.

### User Story Dependency Graph

```text
Setup → Foundational → US1 ─┬→ US2 ─┐
                            └→ US3 ─┴→ US4 → US5 ─┬→ US6
                                                   └→ US7 → US8
US6 + US8 → Polish / full F001 demo
```

### Within Each User Story

1. Viết tests của story trước và xác nhận chúng fail vì behavior chưa tồn tại.
2. Domain/contract rule trước application use case.
3. Persistence/adapter trước endpoint hoặc worker wiring.
4. Chạy test story độc lập tại checkpoint trước khi sang dependent story.

---

## Parallel Opportunities

| Sau khi hoàn thành | Có thể chạy song song |
| --- | --- |
| Phase 1 | T002, T003, T004 |
| T005 | T006–T012 và T016–T017 theo các file riêng |
| Foundational | US1 test tasks T018–T019 |
| US1 | US2 và US3; trong US2: T026–T028/T033; trong US3: T038 |
| US2 + US3 | US4 test tasks T043–T044 |
| US4 | US5 fixture/test tasks T051–T054 |
| US5 | US6 và US7; T062 song song T067 |
| US7 | US8 fixture/test tasks T070–T071 |
| US8 | T076 và T078 trước final T077/T079 |

### Parallel Example: User Story 1

```text
Task T018: Unit-test source business rules.
Task T019: Contract-test source HTTP surface.
```

### Parallel Example: User Story 2

```text
Task T026: Unit-test state/config gate.
Task T027: Integration-test PostgreSQL connection behavior.
Task T028: Implement local credential resolver.
Task T033: Implement reference-only publisher after operation contract is available.
```

### Parallel Example: User Story 3

```text
Task T038: Unit-test scope semantics while US2 adapter work proceeds.
```

### Parallel Example: User Story 4

```text
Task T043: Unit-test discovery/idempotency rules.
Task T044: Contract-test HTTP and queue operations.
```

### Parallel Example: User Story 5

```text
Task T051: Build CRM v1 fixture.
Task T052: Build gold metadata.
Task T053: Write normalizer tests.
Task T054: Write catalog adapter tests.
```

### Parallel Example: User Story 6 and User Story 7

```text
Task T062: Contract-test asset query API.
Task T067: Unit-test deterministic fingerprinting.
```

### Parallel Example: User Story 8

```text
Task T070: Build drift fixture.
Task T071: Unit-test structured diff semantics.
```

---

## Implementation Strategy

### Earliest MVP — Source Registry (US1)

1. Hoàn thành Phase 1 và Phase 2.
2. Hoàn thành US1 (T018–T025).
3. Dừng và xác nhận source registration/list/detail độc lập.

Đây là checkpoint triển khai sớm nhất, nhưng chưa tạo metadata product.

### Recommended Product-Output MVP — Vertical Slice (US1–US6)

1. US1 đăng ký source.
2. US2 mở connection gate; US3 chốt scope song song.
3. US4 tạo observable discovery run.
4. US5 công bố canonical metadata atomically.
5. US6 làm output đọc/kiểm chứng được qua API.
6. Dừng và demo register → test → discover → view trước khi bổ sung rediscovery/drift.

### Incremental Completion

1. Thêm US7 để chống duplicate/version thừa trên unchanged rerun.
2. Thêm US8 để chứng minh version/diff và missing-object semantics.
3. Chạy Phase 11 để tạo full acceptance evidence.

## Scope Discipline

- Không tạo task cho UI, Airbyte, scheduler, cancellation, Layer 2 `ProcessingPlan`, OpenMetadata publishing hoặc source type khác.
- Không tạo task dựng lại F000 environment/dependencies, production IAM/secret manager, dashboard, alerting, SLA, benchmark hay runbook.
- Timeout/retry/log/security chỉ xuất hiện ở nơi bảo vệ trực tiếp bounded workflow, tenant, credential và read-only invariants bắt buộc.
- Mỗi task implementation phải giữ Layer 1 domain/application framework-free và mọi command/query phải nhận tenant context.

## Traceability Summary

| Story | Acceptance criteria | Primary automated evidence |
| --- | --- | --- |
| US1 | AC-001–AC-004 | T018–T019, T024–T025 |
| US2 | AC-005–AC-007, AC-012 config gate | T026–T027, T036–T037 |
| US3 | AC-008–AC-010 | T038, T042 |
| US4 | AC-011–AC-014 | T043–T044, T049–T050 |
| US5 | AC-015–AC-017 | T053–T054, T060–T061 |
| US6 | AC-018–AC-019 | T062, T066 |
| US7 | AC-020 | T067, T069 |
| US8 | AC-021–AC-022 | T071, T074–T075 |
| Full F001 | AC-001–AC-022, SC-001–SC-013 | T077–T079 |

## Notes

- `[P]` chỉ đánh dấu task sửa file riêng và không phụ thuộc task chưa hoàn tất trong cùng nhóm.
- Task IDs là execution order mặc định; dependency graph có ưu tiên cao hơn số ID khi chạy song song.
- Commit theo từng task hoặc nhóm logic nhỏ; không trộn refactor ngoài F001.
- Mỗi checkpoint phải chạy được độc lập với fixture tái lập, không dùng manual demo thay automated tests.

## Phase 12: Convergence

- [X] T080 Chuyển `local://crm-demo` sang role đăng nhập `crm_metadata_reader` chỉ có quyền đọc bằng cách sao chép SCRAM verifier của fixture owner mà không lộ plaintext, cập nhật resolver và security/integration assertions theo plan: Minimal security và Constitution X (partial)
- [X] T081 Hoàn tất T079 bằng clean vertical E2E/demo trên Docker, sửa mọi sai lệch runtime, chạy full quality/contract/security gates và cập nhật verified evidence để chốt SC-001–SC-013 cùng Constitution XII/XIV (partial)
