# Tasks: F002 — Discover PDF/File Collection

**Input**: Design documents from `specs/003-discover-pdf-collection/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`, `quickstart.md`  
**Scope choice**: Ưu tiên nghiệp vụ và lát cắt chạy được; chỉ giữ các việc môi trường, bảo mật và vận hành tối thiểu cần để nghiệm thu F002 và bảo toàn F001.

**Tests**: Bắt buộc vì specification yêu cầu acceptance độc lập, compatibility với F001 và constitution yêu cầu truy vết từ requirement tới automated evidence. Trong từng user story, test được đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì đụng file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có nhãn story
- Mỗi task nêu rõ file cần tạo/sửa và requirement/acceptance chính được chứng minh

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Bổ sung đúng dependency, fixture và object-store tối thiểu để các lát cắt nghiệp vụ có thể phát triển/test lặp lại.

- [X] T001 Pin `boto3==1.43.93` và `pypdf==6.18.1`, cập nhật lockfile đồng bộ trong `pyproject.toml` và `uv.lock`
- [X] T002 [P] Thêm MinIO acceptance service với image đã pin, bucket/credential dev và healthcheck tối thiểu trong `infra/compose.yml` và `.env.example`
- [X] T003 [P] Khai báo cấu trúc fixture, object key, trạng thái mong đợi và nguồn tạo fixture trong `infra/fixtures/pdf/README.md`, `infra/fixtures/pdf/gold-metadata-v1.json` và `infra/fixtures/pdf/source-registration.json`
- [X] T004 [P] Tạo bộ PDF fixture versioned gồm valid, encrypted, corrupted, fake-PDF, non-PDF, duplicate-content và changed-content tại `infra/fixtures/pdf/v1/` và `infra/fixtures/pdf/v2/`
- [X] T005 [P] Ghi nhận version mới của dependency/service phục vụ F002 trong `docs/version-matrix.md`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Mở rộng shared source catalog, domain union, persistence và dispatch boundary mà mọi user story F002 cùng dùng.

**Critical**: Hoàn tất phase này trước khi triển khai bất kỳ user story nào.

- [ ] T006 Viết migration integration test nâng cấp từ schema F001, kiểm tra discriminator, conditional constraint và rollback-safe data preservation trong `tests/integration/layer1/test_f002_migrations.py`
- [ ] T007 Tạo migration mở rộng source/config/scope/asset, summary và `asset_issues` nhưng không tạo hệ registry song song trong `migrations/layer1/versions/f002_0002_pdf_collection.py` (FR-001, FR-025, FR-036)
- [ ] T008 [P] Viết compatibility tests khóa UUID derivation, PostgreSQL fingerprint/diff, queue payload v1.0 và hành vi `/api/v1` của F001 trong `tests/unit/layer1/test_f002_compatibility.py` và `tests/contract/test_f002_f001_compatibility.py` (FR-001, FR-045)
- [ ] T009 Mở rộng source domain bằng `PDF_COLLECTION`, `FileCollectionConfiguration` và validation không chứa credential trong `src/data_platform/layer1/domain/source.py` (FR-001–FR-003, FR-039)
- [ ] T010 [P] Mở rộng scope domain bằng `FileDiscoveryScope`, relative include/exclude rules và deny-wins semantics trong `src/data_platform/layer1/domain/scope.py` (FR-004–FR-006)
- [ ] T011 [P] Thêm `PDF_DOCUMENT`, file external identity, technical observation, canonical metadata, validation status và asset issue value objects trong `src/data_platform/layer1/domain/metadata.py` (FR-021–FR-036)
- [ ] T012 Định nghĩa connector union/protocol, `CompleteDiscoverySnapshot`, present/inconclusive identity và connector registry theo source type trong `src/data_platform/layer1/application/ports/connector.py` (FR-014–FR-016, FR-046)
- [ ] T013 [P] Tổng quát hóa credential request/resolver theo source type nhưng giữ nguyên PostgreSQL contract trong `src/data_platform/layer1/application/ports/credentials.py` (FR-003, FR-039, FR-045)
- [ ] T014 Mở rộng ORM cho discriminator payload, PDF asset state, run counters và asset issues trong `src/data_platform/layer1/infrastructure/db/models.py` và `src/data_platform/layer1/infrastructure/db/base.py` (FR-018, FR-025, FR-033–FR-036)
- [ ] T015 Mở rộng repository serialization, mapping và transaction boundary cho union source/config/scope/asset/issue trong `src/data_platform/layer1/infrastructure/db/repository.py` và `src/data_platform/layer1/application/ports/catalog.py` (FR-001, FR-014, FR-036)
- [ ] T016 [P] Tạo shared `/api/v2` discriminated contract primitives, error envelope và pagination models trong `src/data_platform/layer1/contracts/v2/common.py` và `src/data_platform/layer1/contracts/errors.py` (FR-037, FR-038, FR-045)
- [ ] T017 Tạo `/api/v2` router composition và mount song song với `/api/v1` trong `src/data_platform/layer1/api/v2/router.py` và `src/data_platform/bootstrap.py` (FR-045)
- [ ] T018 Đăng ký source-type connector/credential factories và giữ queue envelope v1.0 trong `src/data_platform/layer1/workers/operation_task.py`, `src/data_platform/layer1/infrastructure/queue/publisher.py` và `src/data_platform/bootstrap.py` (FR-007, FR-045, FR-046)

**Checkpoint**: Schema, domain union, repository boundary và dispatch theo source type đã sẵn sàng; F001 compatibility tests vẫn xanh.

---

## Phase 3: User Story 1 — Register and configure a PDF collection (Priority: P1) 🎯

**Goal**: Người dùng đăng ký object-store PDF collection, đọc lại config/scope versioned và nhận kết quả validation/duplicate rõ ràng mà không lưu secret.

**Independent Test**: Đăng ký một source hợp lệ khi object store chưa chạy; đọc detail/config/scope cho thấy `DRAFT/UNKNOWN`, version `1`, root prefix và relative rules đúng, không có credential material. Thử invalid, secret-bearing và duplicate request để xác nhận không có partial write.

- [ ] T019 [P] [US1] Viết unit tests cho PDF collection config, canonical root prefix, relative scope, deny-wins và secret-field rejection trong `tests/unit/layer1/test_f002_source_scope.py` (AC-001–AC-004, FR-002–FR-006)
- [ ] T020 [P] [US1] Viết contract tests cho register/list/detail/config/scope `/api/v2/sources` bằng discriminated unions và safe errors trong `tests/contract/test_f002_source_api.py` (AC-001–AC-004, FR-037, FR-038)
- [ ] T021 [P] [US1] Viết integration tests cho atomic registration, tenant-scoped duplicate detection và immutable version 1 trong `tests/integration/layer1/test_f002_source_registration.py` (AC-001–AC-003, FR-001–FR-006)
- [ ] T022 [US1] Hiện thực request/response models cho PDF collection registration, config version và file scope version trong `src/data_platform/layer1/contracts/v2/sources.py` (FR-002–FR-006, FR-037)
- [ ] T023 [US1] Mở rộng registration orchestration để validate discriminator, reject secret material và tạo source/config/scope atomically trong `src/data_platform/layer1/application/use_cases/register_source.py` (AC-001, AC-002, FR-001–FR-006)
- [ ] T024 [US1] Mở rộng update orchestration cho immutable config/scope versions và scope-only semantics trong `src/data_platform/layer1/application/use_cases/update_source.py` (FR-004, FR-006, FR-013)
- [ ] T025 [US1] Hiện thực tenant-scoped PDF duplicate lookup và union persistence trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-003, FR-001, FR-002)
- [ ] T026 [US1] Hiện thực register/list/detail/config/scope endpoints trong `src/data_platform/layer1/api/v2/sources.py` và include chúng tại `src/data_platform/layer1/api/v2/router.py` (AC-001–AC-004, FR-037–FR-040)

**Checkpoint**: US1 chạy và nghiệm thu độc lập, chưa cần MinIO hay discovery worker.

---

## Phase 4: User Story 2 — Test read access before discovery (Priority: P1)

**Goal**: Kiểm tra read-only access tới bucket/root prefix bằng credential reference, cập nhật health đúng theo config version và không chạy full discovery.

**Independent Test**: Với một source đã đăng ký, chạy test trên collection tồn tại, thiếu bucket và credential bị từ chối; poll run terminal và kiểm tra health/error mapping. Đổi connection config phải yêu cầu test lại, còn đổi scope không làm mất kết quả access test.

- [ ] T027 [P] [US2] Viết unit tests cho access probe, credential resolution, read-only call set và provider-to-domain error mapping bằng fake S3 client trong `tests/unit/layer1/test_f002_access_test.py` (AC-005–AC-007, FR-003, FR-009–FR-013)
- [ ] T028 [P] [US2] Viết contract tests cho start access test, poll run, terminal result và safe errors trong `tests/contract/test_f002_operations_api.py` (AC-005, AC-006, FR-007–FR-013)
- [ ] T029 [US2] Viết MinIO integration tests cho access success, missing bucket/prefix, rejected credential và zero asset publication trong `tests/integration/layer1/test_f002_object_store_access.py` (AC-005–AC-007, FR-009–FR-013)
- [ ] T030 [P] [US2] Hiện thực typed object-store credential resolver không trả secret ra domain/API/log trong `src/data_platform/layer1/infrastructure/object_store/credentials.py` (FR-003, FR-039)
- [ ] T031 [US2] Hiện thực S3-compatible client factory, access probe và stable error translation trong `src/data_platform/layer1/infrastructure/object_store/connector.py` (FR-009–FR-012, FR-044)
- [ ] T032 [US2] Mở rộng operation execution để test access theo pinned config, cập nhật source health và không enumerate toàn collection trong `src/data_platform/layer1/application/use_cases/execute_operation.py` (AC-005–AC-007, FR-008–FR-013)
- [ ] T033 [US2] Dispatch connection-test operation tới đúng connector và bảo toàn state machine terminal trong `src/data_platform/layer1/workers/operation_task.py` (FR-007, FR-009, FR-046)
- [ ] T034 [US2] Hiện thực start connection-test và get-run endpoints trong `src/data_platform/layer1/api/v2/operations.py`, `src/data_platform/layer1/contracts/v2/operations.py` và `src/data_platform/layer1/api/v2/router.py` (FR-007–FR-013, FR-037)

**Checkpoint**: US2 chứng minh source có thể đọc được và health phản ánh đúng config version, chưa tạo asset.

---

## Phase 5: User Story 3 — Discover and browse PDF metadata asynchronously (Priority: P1)

**Goal**: Liệt kê PDF trong scope, đọc metadata cấu trúc và SHA-256, publish asset/version atomically rồi truy vấn được run, assets và provenance mà tuyệt đối không trích xuất nội dung.

**Independent Test**: Nạp gold collection v1, start discovery, poll tới terminal, đối chiếu summary, asset identity, file facts, SHA-256, PDF properties, provenance và filter API với gold manifest; kiểm tra không có text/OCR/chunk/embedding/LLM output.

- [ ] T035 [P] [US3] Viết unit tests cho exact relative key identity, scope filtering, PDF candidate detection, pagination token validation, deduplication và streaming SHA-256 trong `tests/unit/layer1/test_f002_object_listing.py` (AC-008–AC-010, FR-014, FR-019–FR-024)
- [ ] T036 [P] [US3] Viết unit tests cho pypdf structural inspection của valid/encrypted files và assertion không gọi text extraction/decrypt trong `tests/unit/layer1/test_f002_pdf_inspector.py` (AC-010, AC-012, FR-026–FR-028, FR-041)
- [ ] T037 [P] [US3] Viết contract tests cho discovery start/run summary, asset list/detail/version models, filters và provenance trong `tests/contract/test_f002_discovery_assets_api.py` (AC-008–AC-011, FR-007, FR-018, FR-037–FR-043)
- [ ] T038 [US3] Viết MinIO integration tests cho paginated listing, scope filtering, conditional full-object GET, SHA-256 và PDF metadata trên gold fixtures trong `tests/integration/layer1/test_f002_object_store_discovery.py` (AC-008–AC-010, FR-014, FR-019–FR-028)
- [ ] T039 [US3] Viết integration tests cho initial atomic publication, exact run counters, asset/version queries và provenance trong `tests/integration/layer1/test_f002_initial_publication.py` (AC-008–AC-012, FR-015–FR-018, FR-029–FR-043)
- [ ] T040 [P] [US3] Hiện thực bounded structural PDF inspector và safe metadata normalization trong `src/data_platform/layer1/infrastructure/object_store/pdf.py` (FR-026–FR-028, FR-041)
- [ ] T041 [US3] Hiện thực explicit `ListObjectsV2` pagination, scope/candidate selection, conditional streaming download và SHA-256 trong `src/data_platform/layer1/infrastructure/object_store/connector.py` (FR-014, FR-019–FR-024, FR-044)
- [ ] T042 [P] [US3] Hiện thực canonical file metadata, stable asset identity, validation mapping và fingerprint inputs trong `src/data_platform/layer1/domain/metadata.py` (FR-021–FR-031)
- [ ] T043 [US3] Orchestrate discovery từ pinned inputs thành `CompleteDiscoverySnapshot`, summary counters và immutable terminal run trong `src/data_platform/layer1/application/use_cases/execute_operation.py` (AC-008–AC-012, FR-007–FR-018)
- [ ] T044 [US3] Hiện thực transaction publish cho initial PDF assets, metadata versions, current pointers và run summary trong `src/data_platform/layer1/infrastructure/db/repository.py` (FR-015–FR-018, FR-029–FR-035)
- [ ] T045 [US3] Mở rộng query use cases và v2 response projections cho run/assets/detail/versions/provenance trong `src/data_platform/layer1/application/use_cases/queries.py`, `src/data_platform/layer1/contracts/v2/assets.py` và `src/data_platform/layer1/contracts/v2/operations.py` (FR-018, FR-037–FR-043)
- [ ] T046 [US3] Hiện thực discovery start, run poll, asset list/detail/version endpoints và filters trong `src/data_platform/layer1/api/v2/operations.py`, `src/data_platform/layer1/api/v2/assets.py` và `src/data_platform/layer1/api/v2/router.py` (AC-008–AC-011, FR-007, FR-037–FR-043)
- [ ] T047 [US3] Viết gold-fixture vertical E2E test từ register → access test → discovery → query và đối chiếu manifest trong `tests/e2e/test_f002_discovery_happy_path.py` (SC-001–SC-006, SC-010, SC-013, SC-014)

**Checkpoint**: US1–US3 tạo thành vertical MVP hữu dụng: đăng ký, kiểm tra truy cập, discover và xem metadata PDF.

---

## Phase 6: User Story 4 — Isolate per-file failures and protect atomic publication (Priority: P1)

**Goal**: Một file xấu không làm hỏng collection hợp lệ, nhưng listing không đầy đủ phải fail cả run và không publish partial snapshot hay false missing.

**Independent Test**: Collection chứa valid, encrypted, corrupt, fake-PDF, non-PDF và object biến mất giữa list/get vẫn hoàn tất với asset issue phù hợp; inject pagination/listing failure phải làm run FAILED và giữ nguyên current catalog.

- [ ] T048 [P] [US4] Viết unit tests cho VALID/ENCRYPTED/INVALID/CORRUPTED/UNREADABLE classification, non-PDF skip và safe issue detail trong `tests/unit/layer1/test_f002_file_failures.py` (AC-013–AC-016, FR-016, FR-017, FR-025–FR-028, FR-036)
- [ ] T049 [P] [US4] Viết adapter tests cho disappeared-between-list/get, inconclusive identity, pagination failure và incomplete snapshot trong `tests/unit/layer1/test_f002_snapshot_completeness.py` (AC-016, AC-017, FR-014–FR-017)
- [ ] T050 [US4] Viết integration tests xác nhận issue persistence đồng transaction và incomplete discovery không đổi current catalog trong `tests/integration/layer1/test_f002_failure_isolation.py` (AC-013–AC-017, FR-015–FR-018, FR-036)
- [ ] T051 [P] [US4] Viết contract tests cho asset issue list, filters và non-sensitive error payload trong `tests/contract/test_f002_asset_issues_api.py` (AC-013–AC-016, FR-036–FR-040)
- [ ] T052 [US4] Hiện thực per-file isolation, validation/skip/warning/invalid counters và inconclusive identity capture trong `src/data_platform/layer1/infrastructure/object_store/connector.py` (FR-014, FR-016–FR-018, FR-025–FR-028)
- [ ] T053 [US4] Enforce complete-listing gate và abort-before-publication semantics trong `src/data_platform/layer1/application/use_cases/execute_operation.py` (AC-017, FR-015, FR-017)
- [ ] T054 [US4] Hiện thực idempotent asset issue persistence và atomic rollback của partial snapshot trong `src/data_platform/layer1/infrastructure/db/repository.py` (FR-015–FR-018, FR-036)
- [ ] T055 [US4] Hiện thực asset issue query/filter endpoint trong `src/data_platform/layer1/application/use_cases/queries.py`, `src/data_platform/layer1/contracts/v2/assets.py` và `src/data_platform/layer1/api/v2/assets.py` (FR-036–FR-040)

**Checkpoint**: File-level degradation được quan sát đầy đủ; collection-level incompleteness không thể làm hỏng current catalog.

---

## Phase 7: User Story 5 — Preserve unchanged assets and version changed files (Priority: P1)

**Goal**: Rerun không đổi không sinh duplicate/version; thay content cùng path tạo đúng một metadata version và diff; mtime-only không tạo version; cùng checksum khác path vẫn là hai assets.

**Independent Test**: Discover v1 hai lần, chỉnh mtime-only, sau đó discover v2 có một file đổi content và một file duplicate-content ở path khác; đối chiếu stable IDs, checksums, fingerprints, version count, current pointer, diff và summary.

- [ ] T056 [P] [US5] Viết unit tests cho canonical fingerprint, deterministic diff, volatile-field exclusion và content-change semantics trong `tests/unit/layer1/test_f002_metadata_versioning.py` (AC-018–AC-021, FR-029–FR-034)
- [ ] T057 [US5] Viết integration tests cho unchanged rerun, mtime-only, changed same-path và same-checksum different-path publication trong `tests/integration/layer1/test_f002_versioning.py` (AC-018–AC-021, FR-018, FR-029–FR-035)
- [ ] T058 [US5] Hiện thực canonical PDF fingerprint và deterministic metadata diff dùng shared F001 rules trong `src/data_platform/layer1/domain/metadata.py` (FR-029–FR-034, FR-045)
- [ ] T059 [US5] Hiện thực added/unchanged/changed classification, version insert suppression, current pointer update và counters trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-018–AC-021, FR-018, FR-029–FR-035)
- [ ] T060 [P] [US5] Mở rộng v2 metadata version/diff response models cho PDF fields trong `src/data_platform/layer1/contracts/v2/assets.py` (FR-032–FR-034, FR-037)
- [ ] T061 [US5] Trả ordered version history và deterministic diff qua query/API trong `src/data_platform/layer1/application/use_cases/queries.py` và `src/data_platform/layer1/api/v2/assets.py` (AC-019, FR-032–FR-034, FR-042)
- [ ] T062 [US5] Bổ sung fixture transition v1→v2 và expected summary/version/diff vào `infra/fixtures/pdf/gold-metadata-v2.json` (SC-003–SC-006)

**Checkpoint**: Catalog ổn định qua rerun và phản ánh đúng thay đổi nội dung theo cùng identity.

---

## Phase 8: User Story 6 — Mark missing files and reactivate them safely (Priority: P2)

**Goal**: File vắng mặt trong complete successful run chuyển `NOT_OBSERVED` mà không bị xóa; khi trở lại dùng lại asset identity và áp dụng version rules; failed/incomplete/new-scope exclusion không tạo false missing.

**Independent Test**: Discover file, xóa rồi chạy complete discovery, restore cùng path rồi chạy lại; kiểm tra status/provenance/history/identity. Lặp với failed run và scope loại file để xác nhận không có false missing.

- [ ] T063 [P] [US6] Viết unit tests cho present/inconclusive/scope-excluded identity sets và missing eligibility rules trong `tests/unit/layer1/test_f002_missing_rules.py` (AC-022–AC-024, FR-015–FR-017, FR-035)
- [ ] T064 [US6] Viết integration tests cho missing, reactivation same/different content, failed run và scope-change exclusions trong `tests/integration/layer1/test_f002_missing_reactivation.py` (AC-022–AC-024, FR-035)
- [ ] T065 [US6] Hiện thực complete-snapshot missing transition, reactivation, same identity reuse và provenance update trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-022–AC-024, FR-015–FR-017, FR-035)
- [ ] T066 [US6] Mở rộng asset query projection/filter cho `ACTIVE`/`NOT_OBSERVED`, last observed run/time và source-relative path trong `src/data_platform/layer1/application/use_cases/queries.py` và `src/data_platform/layer1/contracts/v2/assets.py` (FR-035, FR-040, FR-043)
- [ ] T067 [US6] Thêm remove/restore/scope-change fixture actions và expected catalog states trong `infra/fixtures/pdf/lifecycle-scenarios.json` (SC-007, SC-008)
- [ ] T068 [US6] Viết vertical E2E test cho disappearance → missing → reactivation và false-missing guards trong `tests/e2e/test_f002_missing_reactivation.py` (SC-007, SC-008)

**Checkpoint**: Lifecycle của file được bảo toàn không destructive và không phụ thuộc một lần quan sát lỗi.

---

## Phase 9: User Story 7 — Make discovery idempotent under retries and concurrency (Priority: P2)

**Goal**: Retry cùng idempotency key hoặc duplicate worker delivery dùng lại một logical run; concurrent different-key request bị từ chối rõ ràng; terminal run không thể bị mở lại.

**Independent Test**: Gửi hai start requests cùng key, một request key khác trong lúc active và deliver cùng queue message hai lần; xác nhận một logical run, một publication, stable terminal state và conflict payload đúng.

- [ ] T069 [P] [US7] Viết API contract tests cho same-key replay, mismatched key reuse và active-run conflict trong `tests/contract/test_f002_idempotency_api.py` (AC-025, FR-007, FR-008, FR-037, FR-038)
- [ ] T070 [US7] Viết integration tests cho concurrent start, duplicate worker delivery, single publication và immutable terminal state trong `tests/integration/layer1/test_f002_idempotency_concurrency.py` (AC-025, FR-007, FR-008)
- [ ] T071 [US7] Mở rộng start-operation orchestration và v2 endpoint để tái sử dụng shared idempotency/concurrency rules của F001 trong `src/data_platform/layer1/application/use_cases/start_operation.py` và `src/data_platform/layer1/api/v2/operations.py` (AC-025, FR-007, FR-008, FR-045)
- [ ] T072 [US7] Guard duplicate/out-of-order PDF worker delivery và terminal transition trong `src/data_platform/layer1/workers/operation_task.py` và `src/data_platform/layer1/application/use_cases/execute_operation.py` (FR-007, FR-008, FR-046)

**Checkpoint**: Retry và concurrency không thể tạo duplicate run, duplicate asset/version hoặc thay đổi terminal result.

---

## Phase 10: Polish & Cross-Cutting Validation

**Purpose**: Khóa compatibility, hợp đồng, traceability và demo path; không mở rộng thêm nghiệp vụ ngoài F002.

- [ ] T073 [P] Mở rộng architecture boundary tests cho object-store adapter, pypdf isolation và source-type registry trong `tests/architecture/test_boundaries.py` (FR-041, FR-046)
- [ ] T074 [P] Thêm security-invariant tests tối thiểu cho tenant isolation, secret redaction, read-only S3 calls và no-content-extraction trong `tests/security/test_f002_security_invariants.py` (FR-039–FR-041, SC-012–SC-014)
- [ ] T075 [P] Mở rộng contract validator để kiểm tra OpenAPI v2 local refs, operation-task schema v1.0 và compatibility assertions trong `scripts/verify_contracts.py` và `tests/contract/test_f002_contract_artifacts.py` (FR-037, FR-045)
- [ ] T076 Bổ sung `pdf-fixture`, `pdf-demo` và F002 verify scenario vào `scripts/dev.py` để chạy register → access → discover → query → lifecycle bằng fixture đã pin (SC-001–SC-011)
- [ ] T077 [P] Cập nhật hướng dẫn chạy/nghiệm thu và giới hạn no-content-extraction trong `README.md` và `specs/003-discover-pdf-collection/quickstart.md` (FR-041, SC-015, SC-016)
- [ ] T078 Chạy toàn bộ F001+F002 unit/contract/integration/security/architecture suites và sửa regression tại `tests/` cho tới khi compatibility gate xanh (FR-045, SC-001–SC-014)
- [ ] T079 Chạy lại quickstart bằng môi trường sạch, lưu acceptance evidence và expected-vs-actual summary tại `artifacts/f002/acceptance-report.md` (SC-001–SC-016)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T003/T004 có thể song song với T001/T002.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1; chặn mọi user story.
- **US1**: Phụ thuộc Phase 2; không cần object store đang chạy.
- **US2**: Phụ thuộc US1 vì cần source/config đã đăng ký.
- **US3**: Phụ thuộc US2 để discovery chỉ chạy sau access gate hợp lệ.
- **US4**: Phụ thuộc US3; mở rộng pipeline bằng failure isolation/completeness.
- **US5**: Phụ thuộc US3; có thể triển khai song song với US4 sau khi initial publication ổn định.
- **US6**: Phụ thuộc US3 và US5 vì reactivation dùng versioning rules; không phụ thuộc US4 implementation ngoài complete-snapshot contract ở Phase 2.
- **US7**: Phụ thuộc US3; có thể triển khai song song với US4/US5, rồi chạy lại test sau US6.
- **Phase 10 — Polish**: Phụ thuộc tất cả story cần phát hành.

### User Story Dependency Graph

```text
Setup → Foundational → US1 → US2 → US3 ─┬→ US4 ───────────────┐
                                        ├→ US5 → US6 ─────────┼→ Polish
                                        └→ US7 ───────────────┘
```

### Within Each User Story

1. Viết và chạy test để thấy fail vì capability còn thiếu.
2. Hoàn thiện domain/contracts trước orchestration khi story cần kiểu dữ liệu mới.
3. Hoàn thiện adapter/repository trước endpoint hoặc worker kết nối chúng.
4. Chạy independent test của story và toàn bộ test story trước khi chuyển phase.

---

## Parallel Opportunities by Story

### US1

```text
T019 source/scope unit tests || T020 API contract tests || T021 registration integration tests
```

### US2

```text
T027 access unit tests || T028 operation contract tests || T030 credential resolver
```

### US3

```text
T035 listing/checksum tests || T036 PDF inspector tests || T037 API contract tests
T040 PDF inspector implementation || T042 canonical metadata implementation
```

### US4

```text
T048 classification tests || T049 completeness tests || T051 issue API contract tests
```

### US5

```text
T056 fingerprint/diff unit tests || T060 version response contracts
```

### US6

```text
T063 missing-rule unit tests || T067 lifecycle fixture actions
```

### US7

```text
T069 idempotency contract tests || preparation of T070 concurrency integration harness
```

---

## Implementation Strategy

### Fastest Demonstrable Product

1. Hoàn thành Setup + Foundational.
2. Hoàn thành US1 để có source lifecycle độc lập.
3. Hoàn thành US2 để chứng minh read access an toàn.
4. Hoàn thành US3 để có vertical MVP thực sự: register → test → discover → browse metadata.
5. Demo và đối chiếu gold manifest trước khi mở rộng robustness/versioning.

### Incremental Delivery

1. **Registration slice**: US1.
2. **Useful vertical MVP**: US1 + US2 + US3.
3. **P1 completeness**: thêm US4 + US5.
4. **Lifecycle/retry hardening**: thêm US6 + US7.
5. Chạy Polish gates và quickstart acceptance cuối cùng.

### Scope Guardrails

- Không thêm OCR, text extraction, chunking, embeddings, LLM enrichment hoặc content preview.
- Không tạo registry, worker protocol hay metadata-version system thứ hai cho PDF.
- Không dùng ETag làm content identity; SHA-256 là checksum quyết định thay đổi.
- Không đánh dấu missing nếu listing không complete hoặc identity đang inconclusive.
- Không mở rộng sang production hardening ngoài các invariants tối thiểu đã liệt kê trong Phase 10.
