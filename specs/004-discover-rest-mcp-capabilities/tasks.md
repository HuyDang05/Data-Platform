# Tasks: F003 — Discover REST API and MCP Capabilities

**Input**: Design documents from `specs/004-discover-rest-mcp-capabilities/`  
**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`, `contracts/`,
`quickstart.md`  
**Scope choice**: Ưu tiên nghiệp vụ, logic discovery và catalog output. REST (F003A) và MCP
(F003B) triển khai tuần tự nhưng dùng chung source/run/canonical/versioning contracts. Chỉ giữ
security, timeout và operational work trực tiếp bảo vệ secret, tenant, no-action và snapshot
correctness.

**Tests**: Bắt buộc vì specification yêu cầu automated acceptance, hai subflow độc lập, fixture
counters, compatibility F000–F002 và traceability requirement → acceptance → test. Trong mỗi
user story, test được đặt trước implementation tương ứng.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Có thể làm song song vì chạm file độc lập và không phụ thuộc task chưa hoàn tất
- **[USn]**: User story trong `spec.md`; Setup, Foundational và Polish không có story label
- Mọi task có đường dẫn cụ thể và requirement/acceptance chính để thực thi không cần đoán scope

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Pin đúng dependency/profile và tạo khung fixture tối thiểu cho hai subflow.

- [X] T001 Pin runtime `httpx==0.28.1`, `PyYAML==6.0.3`, `openapi-spec-validator==0.8.5`, `referencing==0.37.0`, `rfc8785==0.1.4` và `mcp==1.29.0` không CLI extras trong `pyproject.toml` và `uv.lock`
- [X] T002 [P] Ghi OpenAPI 3.1.1, MCP 2025-11-25, dependency/adapter versions và fingerprint algorithm `sha256-jcs-f003-v1` trong `docs/version-matrix.md` (FR-REST-002, FR-MCP-002, SC-010)
- [X] T003 [P] Tạo manifest, expected counters và source-registration inputs cho REST gold family trong `infra/fixtures/openapi/README.md`, `infra/fixtures/openapi/gold-v1.json` và `infra/fixtures/openapi/source-registration.json` (AC-003–AC-012)
- [X] T004 [P] Tạo manifest, expected capabilities/policies/counters và source-registration inputs cho MCP gold family trong `infra/fixtures/mcp/README.md`, `infra/fixtures/mcp/gold-v1.json` và `infra/fixtures/mcp/source-registration.json` (AC-013–AC-026)

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Mở rộng shared Layer 1 source/run/asset model, persistence, publication và v3
contract mà cả REST và MCP cùng dùng, không tạo registry/catalog song song.

**Critical**: Hoàn tất phase này trước mọi user story.

- [ ] T005 Viết migration integration tests nâng từ populated F002 schema, kiểm tra new discriminator/state/asset checks, generic issue fields, missing counters và guarded downgrade trong `tests/integration/layer1/test_f003_migrations.py` (FR-SHARED-001, FR-CAN-001–FR-CAN-006)
- [ ] T006 [P] Viết compatibility tests khóa F001/F002 source/asset UUID, fingerprints, `/api/v1`, `/api/v2` và task-v1 wire shape trong `tests/contract/test_f003_legacy_compatibility.py` và `tests/unit/layer1/test_f003_fingerprint_compatibility.py` (FR-SHARED-001, FR-CAN-004)
- [ ] T007 [P] Viết domain tests cho expanded run transitions, immutable terminals, late-callback rejection và partial/non-promotable semantics trong `tests/unit/layer1/test_f003_operation_states.py` (FR-SHARED-005–FR-SHARED-006, AC-031)
- [ ] T008 [P] Viết domain tests cho generic capability identity, RFC 8785 fingerprint envelope, generic issues và complete snapshot invariants trong `tests/unit/layer1/test_f003_shared_metadata.py` (FR-CAN-001–FR-CAN-005, FR-INV-006)
- [ ] T009 [P] Viết contract artifact tests cho reviewed `/api/v3`, closed unions, forbidden execution endpoints và exact task-v1 semantic equality trong `tests/contract/test_f003_contract_artifacts.py` (FR-SHARED-003, FR-SHARED-007, FR-MCP-003)
- [ ] T010 Tạo expand migration cho source/config/scope/asset/run checks, `consecutive_missing_count`, tool policy filters và generic issue subject/location trong `migrations/layer1/versions/f003_0003_rest_mcp_capabilities.py` (FR-SHARED-001, FR-CAN-001–FR-CAN-006)
- [ ] T011 Mở rộng shared source/configuration và scope discriminators cho `REST_API`, `MCP`, `OPENAPI`, `MCP_STREAMABLE_HTTP`, `MCP_TRUSTED_STDIO`, `API_OPERATION` và `MCP_CAPABILITY` trong `src/data_platform/layer1/domain/source.py` và `src/data_platform/layer1/domain/scope.py` (FR-SHARED-001, FR-REST-001, FR-MCP-001)
- [ ] T012 Mở rộng state machine, terminal compare-and-set rules và safe F003 error catalog trong `src/data_platform/layer1/domain/operation.py` và `src/data_platform/layer1/contracts/errors.py` (FR-SHARED-005–FR-SHARED-006, FR-INV-004–FR-INV-005)
- [ ] T013 Mở rộng canonical asset/identity/metadata unions, generic change categories, issue subjects và versioned JCS helper mà không đổi F001/F002 algorithms trong `src/data_platform/layer1/domain/metadata.py` (FR-CAN-001–FR-CAN-005)
- [ ] T014 Định nghĩa provider-neutral REST/MCP connector scans, complete snapshot envelope, ephemeral credential/document/server-definition ports và registries trong `src/data_platform/layer1/application/ports/connector.py`, `src/data_platform/layer1/application/ports/credentials.py`, `src/data_platform/layer1/application/ports/metadata_document.py` và `src/data_platform/layer1/application/ports/server_definition.py` (FR-SHARED-002–FR-SHARED-006)
- [ ] T015 Mở rộng ORM mappings cho new source/config/scope/asset/run/issue branches và indexes trong `src/data_platform/layer1/infrastructure/db/models.py` và `src/data_platform/layer1/infrastructure/db/base.py` (FR-SHARED-001, FR-CAN-001–FR-CAN-006)
- [ ] T016 Generalize repository serialization và atomic initial publication để nhận mọi `CompleteDiscoverySnapshot`, giữ previous F001/F002 publication behavior và reject incomplete snapshot trong `src/data_platform/layer1/infrastructure/db/repository.py` và `src/data_platform/layer1/application/ports/catalog.py` (FR-SHARED-004–FR-SHARED-006, FR-CAN-002–FR-CAN-004)
- [ ] T017 Tạo shared v3 common/source/run/asset/error contract primitives và projections không làm đổi v1/v2 trong `src/data_platform/layer1/contracts/v3/common.py`, `src/data_platform/layer1/contracts/v3/sources.py`, `src/data_platform/layer1/contracts/v3/operations.py`, `src/data_platform/layer1/contracts/v3/assets.py` và `src/data_platform/layer1/contracts/v3/__init__.py` (FR-SHARED-001, FR-SHARED-003, FR-SHARED-007)
- [ ] T018 Tạo `/api/v3` router shell, mount song song v1/v2 và giữ shared access context trong `src/data_platform/layer1/api/v3/router.py`, `src/data_platform/layer1/api/v3/__init__.py` và `src/data_platform/bootstrap.py` (FR-SHARED-007, FR-INV-002)
- [ ] T019 Generalize worker executor/credential/connector dispatch theo source type trong `src/data_platform/layer1/workers/operation_task.py`, `src/data_platform/layer1/application/use_cases/execute_operation.py` và `src/data_platform/bootstrap.py` nhưng giữ `Layer1OperationTaskV1` unchanged (FR-SHARED-003–FR-SHARED-005)
- [ ] T020 Mở rộng contract verifier để validate reviewed OpenAPI v3 và exact v1/v2/task-v1 compatibility trong `scripts/verify_contracts.py` (FR-SHARED-007, FR-INV-001)

**Checkpoint**: Shared schema/domain/publication/v3 contract sẵn sàng; toàn bộ F001/F002
compatibility tests xanh.

---

## Phase 3: User Story 1 — Discover REST API from OpenAPI (Priority: P1) 🎯 MVP

**Goal**: Register/test/discover một OpenAPI 3.1.1 source, catalog đúng năm in-scope
`API_OPERATION` assets với full contract metadata/provenance và 0 business request.

**Independent Test**: Chạy register → source test → discovery → asset query trên static/HTTP
REST fixtures mà không khởi động MCP server; đối chiếu năm assets, issues/references và
business-call counter = 0.

- [ ] T021 [P] [US1] Viết strict JSON/YAML, OpenAPI 3.1.1 validation và invalid/empty/duplicate-key/profile tests trong `tests/unit/layer1/test_f003_openapi_parser.py` (AC-002, FR-REST-002–FR-REST-003, FR-REST-009)
- [ ] T022 [P] [US1] Viết bounded reference graph tests cho local/relative/external `$ref`, `$id`, `$anchor`, circular, blocked, unresolved và budget outcomes trong `tests/unit/layer1/test_f003_openapi_references.py` (AC-009–AC-012, FR-REST-008)
- [ ] T023 [P] [US1] Viết REST scope/identity/canonicalization tests cho deny-wins, uppercase method, exact path, template collision, missing/duplicate `operationId` và JCS stability trong `tests/unit/layer1/test_f003_rest_metadata.py` (AC-003, AC-006–AC-008, FR-REST-005–FR-REST-007, FR-CAN-004)
- [ ] T024 [P] [US1] Viết v3 contract tests cho REST source register/config/scope, run result, `API_OPERATION` detail/version và safe errors trong `tests/contract/test_f003_rest_api.py` (AC-001–AC-004, FR-REST-001–FR-REST-005)
- [ ] T025 [US1] Viết adapter integration tests cho managed/approved-HTTPS document fetch, external references, exact five-operation scope và business-call counter = 0 trong `tests/integration/layer1/test_f003_openapi_discovery.py` (AC-003–AC-012, FR-REST-003–FR-REST-010)
- [ ] T026 [US1] Viết repository integration test cho initial REST complete snapshot, operation assets, issues, run summary và last-known-good preservation khi document invalid trong `tests/integration/layer1/test_f003_rest_publication.py` (AC-002–AC-004, FR-SHARED-006, FR-CAN-001–FR-CAN-003)
- [ ] T027 [P] [US1] Tạo OpenAPI v1 gold document, allowed external schema và invalid/blocked/circular/duplicate-operation variants trong `infra/fixtures/openapi/v1/`, `infra/fixtures/openapi/external/` và `infra/fixtures/openapi/variants/` (AC-002–AC-012)
- [ ] T028 [US1] Hiện thực `OpenApiConfiguration`, document-reference/budget validation, `ApiOperationScope` và deterministic endpoint/scope fingerprints trong `src/data_platform/layer1/domain/source.py` và `src/data_platform/layer1/domain/scope.py` (FR-REST-001–FR-REST-002, FR-REST-007)
- [ ] T029 [US1] Hiện thực managed/approved-HTTPS metadata fetcher và bounded reference graph không cho parser tự network-load trong `src/data_platform/layer1/infrastructure/openapi/fetcher.py` và `src/data_platform/layer1/infrastructure/openapi/references.py` (FR-REST-003, FR-REST-008, FR-INV-003)
- [ ] T030 [US1] Hiện thực OpenAPI connector strict parse/validate, service metadata, operation collection, scope filtering và located issues mà không gọi declared server trong `src/data_platform/layer1/infrastructure/openapi/connector.py` và `src/data_platform/layer1/infrastructure/openapi/__init__.py` (FR-REST-003–FR-REST-010)
- [ ] T031 [US1] Hiện thực API operation identity, canonical contract metadata, JCS fingerprint, provenance và duplicate identity/operationId handling trong `src/data_platform/layer1/domain/metadata.py` (FR-REST-004–FR-REST-006, FR-CAN-001–FR-CAN-004)
- [ ] T032 [US1] Mở rộng registration/update và credential resolution cho anonymous hoặc `credential_ref` OpenAPI source trong `src/data_platform/layer1/application/use_cases/register_source.py`, `src/data_platform/layer1/application/use_cases/update_source.py` và `src/data_platform/layer1/application/ports/credentials.py` (AC-001, FR-REST-001, FR-INV-001)
- [ ] T033 [US1] Orchestrate REST connection test/discovery từ pinned config/scope thành complete/non-promotable result và atomic publication trong `src/data_platform/layer1/application/use_cases/execute_operation.py` và `src/data_platform/layer1/workers/operation_task.py` (AC-002–AC-005, FR-SHARED-002–FR-SHARED-006)
- [ ] T034 [US1] Hiện thực REST v3 source/run/asset projections và register/test/discover/query endpoints trong `src/data_platform/layer1/contracts/v3/sources.py`, `src/data_platform/layer1/contracts/v3/operations.py`, `src/data_platform/layer1/contracts/v3/assets.py`, `src/data_platform/layer1/api/v3/sources.py`, `src/data_platform/layer1/api/v3/operations.py` và `src/data_platform/layer1/api/v3/assets.py` (AC-001–AC-004, FR-SHARED-007)
- [ ] T035 [US1] Viết independent REST vertical E2E register → test → discover → query/provenance và assert zero business calls trong `tests/e2e/test_f003_rest_discovery.py` (AC-001–AC-012, SC-001–SC-002, SC-004, SC-010–SC-011)

**Checkpoint**: F003A là MVP demo được độc lập; không cần MCP runtime.

---

## Phase 4: User Story 2 — Discover MCP Capabilities Safely (Priority: P1)

**Goal**: Register/test/discover MCP 2025-11-25, catalog resources/templates/tools đúng scope,
ghi server/profile/provenance và giữ mọi forbidden method counter bằng 0.

**Independent Test**: Chạy subflow với MCP fixture server khi không có REST fixture; đối chiếu
2 resources, 1 template, 4 tools, pagination/protocol behavior và zero resource-read/tool-call.

- [ ] T036 [P] [US2] Viết MCP configuration/scope tests cho Streamable HTTP, trusted stdio reference, pinned profile, finite limits, deny-wins và arbitrary shell rejection trong `tests/unit/layer1/test_f003_mcp_source_scope.py` (AC-013–AC-015, FR-MCP-001–FR-MCP-002)
- [ ] T037 [P] [US2] Viết MCP lifecycle/pagination tests cho initialize/initialized, advertised lists, opaque cursor, repeated cursor, limit, disconnect và `list_changed` incompleteness trong `tests/unit/layer1/test_f003_mcp_listing.py` (AC-013–AC-020, FR-MCP-002–FR-MCP-003, FR-MCP-010–FR-MCP-011)
- [ ] T038 [P] [US2] Viết v3 contract tests cho MCP source branches, capability run summary, resource/template/tool metadata, issue location và absence of invocation endpoints trong `tests/contract/test_f003_mcp_api.py` (AC-013–AC-021, FR-MCP-001–FR-MCP-007)
- [ ] T039 [US2] Viết Streamable HTTP và trusted stdio adapter integration tests cho negotiation, all listing pages, malformed/duplicate capability và zero forbidden methods trong `tests/integration/layer1/test_f003_mcp_discovery.py` (AC-013–AC-021, FR-MCP-002–FR-MCP-011)
- [ ] T040 [P] [US2] Tạo pinned MCP fixture server với resources/templates/tools, pagination, incompatible/malformed/duplicate/list-changed variants và per-method counters trong `infra/fixtures/mcp/server.py` và `infra/fixtures/mcp/variants.py` (AC-013–AC-021)
- [ ] T041 [US2] Hiện thực MCP remote/trusted-stdio configuration, capability scope và stable source/scope fingerprints trong `src/data_platform/layer1/domain/source.py` và `src/data_platform/layer1/domain/scope.py` (FR-MCP-001–FR-MCP-002)
- [ ] T042 [US2] Hiện thực ephemeral MCP credential và allowlisted server-definition resolvers không nhận shell string trong `src/data_platform/layer1/infrastructure/mcp/credentials.py` và `src/data_platform/layer1/infrastructure/mcp/server_definitions.py` (FR-MCP-001, FR-INV-001)
- [ ] T043 [US2] Hiện thực MCP 1.29 adapter profile-gated 2025-11-25 chỉ expose initialization/resources/templates/tools listing, pagination và safe error mapping trong `src/data_platform/layer1/infrastructure/mcp/connector.py` và `src/data_platform/layer1/infrastructure/mcp/__init__.py` (FR-MCP-002–FR-MCP-003, FR-MCP-010–FR-MCP-011)
- [ ] T044 [US2] Hiện thực MCP resource/template/tool identities, canonical metadata, provenance, duplicate quarantine và untrusted-description preservation trong `src/data_platform/layer1/domain/metadata.py` (FR-MCP-004–FR-MCP-007, FR-MCP-009, FR-CAN-001–FR-CAN-004)
- [ ] T045 [US2] Orchestrate MCP source test/discovery, completeness gate, issues/summary và atomic publication từ pinned inputs trong `src/data_platform/layer1/application/use_cases/execute_operation.py` và `src/data_platform/layer1/workers/operation_task.py` (AC-013–AC-021, FR-SHARED-002–FR-SHARED-006)
- [ ] T046 [US2] Hiện thực MCP v3 source/run/resource/tool projections và endpoint branches trong `src/data_platform/layer1/contracts/v3/sources.py`, `src/data_platform/layer1/contracts/v3/operations.py`, `src/data_platform/layer1/contracts/v3/assets.py`, `src/data_platform/layer1/api/v3/sources.py`, `src/data_platform/layer1/api/v3/operations.py` và `src/data_platform/layer1/api/v3/assets.py` (FR-MCP-001–FR-MCP-007, FR-SHARED-007)
- [ ] T047 [US2] Wire MCP connector/credential/server-definition factories và fixture definitions tại composition root trong `src/data_platform/bootstrap.py` (FR-MCP-001–FR-MCP-003)
- [ ] T048 [US2] Viết independent MCP vertical E2E register → test → discover → query và assert zero resource read/prompt/tool/sampling/elicitation calls trong `tests/e2e/test_f003_mcp_discovery.py` (AC-013–AC-021, SC-001, SC-003–SC-004, SC-010)

**Checkpoint**: F003B catalog được MCP capabilities độc lập; mọi execution/content path vắng.

---

## Phase 5: User Story 3 — Classify and Block MCP Tools (Priority: P1)

**Goal**: Tạo deterministic tool risk/execution policy cho four gold tools mà không dùng
name/description/LLM làm bằng chứng và không cấp quyền invoke.

**Independent Test**: Chạy policy evaluator và MCP fixture trên `search_customer`,
`create_return`, `delete_customer`, `ambiguous_tool`; kiểm tra expected risk/policy,
prompt-injection inert và tool invocation count = 0.

- [ ] T049 [P] [US3] Viết policy matrix unit tests cho explicit side effect, missing/conflicting annotations, internal allow/deny, misleading name/description và read-only eligibility trong `tests/unit/layer1/test_f003_tool_policy.py` (AC-022–AC-026, FR-MCP-008–FR-MCP-009)
- [ ] T050 [P] [US3] Viết contract tests cho tool risk/policy fields, allowed enum combinations và risk/policy asset filters trong `tests/contract/test_f003_tool_policy_api.py` (AC-022–AC-026, FR-MCP-006, FR-MCP-008)
- [ ] T051 [US3] Viết fixture integration test cho four tool classifications, malicious description, policy reasons/version và tool-call counter = 0 trong `tests/integration/layer1/test_f003_tool_policy.py` (AC-022–AC-026, SC-005)
- [ ] T052 [US3] Hiện thực deterministic `ToolPolicyEvaluator`, policy input/result values và default-deny rules trong `src/data_platform/layer1/domain/tool_policy.py` (FR-MCP-008–FR-MCP-009)
- [ ] T053 [US3] Tích hợp policy evaluation vào MCP tool normalization và include risk/policy/version trong JCS fingerprint mà không thêm invocation port trong `src/data_platform/layer1/domain/metadata.py` và `src/data_platform/layer1/application/use_cases/execute_operation.py` (FR-MCP-006, FR-MCP-008, FR-CAN-004)
- [ ] T054 [US3] Hiện thực current tool-risk/policy persistence, v3 projections và query filters trong `src/data_platform/layer1/infrastructure/db/repository.py`, `src/data_platform/layer1/application/use_cases/queries.py`, `src/data_platform/layer1/contracts/v3/assets.py` và `src/data_platform/layer1/api/v3/assets.py` (AC-022–AC-026, FR-SHARED-007)
- [ ] T055 [US3] Mở rộng MCP E2E để xác nhận four gold outcomes, injected instruction inert, `READ_ONLY_ALLOWED` chỉ là metadata và invocation count = 0 trong `tests/e2e/test_f003_mcp_tool_policy.py` (SC-004–SC-005, SC-012)

**Checkpoint**: Toàn bộ P1 business output hoàn chỉnh; tool catalog không bị hiểu thành runtime.

---

## Phase 6: User Story 4 — Rerun, Versioning and Drift Detection (Priority: P2)

**Goal**: Unchanged rerun không duplicate/version; REST/MCP schema hoặc policy drift tạo đúng
version/change set; chỉ complete snapshot tạo missing/deprecated.

**Independent Test**: Discover v1 hai lần, chuyển từng fixture sang v2, chạy complete removal
ba lần và inject incomplete run; đối chiếu stable IDs, versions, changes, lifecycle và
last-known-good.

- [ ] T056 [P] [US4] Viết unit tests cho REST/MCP semantic projections, `sha256-jcs-f003-v1`, volatile-field exclusion và structured change categories trong `tests/unit/layer1/test_f003_metadata_versioning.py` (AC-027–AC-029, FR-CAN-004–FR-CAN-005)
- [ ] T057 [US4] Viết repository integration tests cho unchanged rerun, REST schema/security drift, MCP schema/policy drift và single next-version publication trong `tests/integration/layer1/test_f003_versioning.py` (AC-027–AC-029, SC-006–SC-007)
- [ ] T058 [US4] Viết integration tests cho complete missing, third-absence deprecation, reactivation và failed/partial/cancelled/timed-out no-missing behavior trong `tests/integration/layer1/test_f003_missing_snapshots.py` (AC-030–AC-031, SC-008–SC-009)
- [ ] T059 [US4] Hiện thực deterministic REST/MCP diff classification và before/after subjects trong `src/data_platform/layer1/domain/metadata.py` (FR-CAN-004–FR-CAN-005)
- [ ] T060 [US4] Hiện thực generic added/unchanged/changed/reactivated classification, version suppression/insertion và current pointers trong `src/data_platform/layer1/infrastructure/db/repository.py` (AC-027–AC-029, FR-CAN-004)
- [ ] T061 [US4] Hiện thực complete-snapshot missing counter, v3 `MISSING` projection, default-third `DEPRECATED`, reactivation và incomplete guards trong `src/data_platform/layer1/infrastructure/db/repository.py` và `src/data_platform/layer1/application/use_cases/execute_operation.py` (AC-030–AC-031, FR-CAN-006)
- [ ] T062 [P] [US4] Tạo REST/MCP v2 drift, removal, reappearance và expected change/lifecycle manifests trong `infra/fixtures/openapi/v2/`, `infra/fixtures/mcp/gold-v2.json` và `infra/fixtures/mcp/lifecycle-scenarios.json` (AC-027–AC-031)
- [ ] T063 [US4] Hiện thực ordered version history và version-comparison query/endpoint trong `src/data_platform/layer1/application/use_cases/queries.py`, `src/data_platform/layer1/contracts/v3/assets.py` và `src/data_platform/layer1/api/v3/assets.py` (AC-028–AC-029, FR-SHARED-007)
- [ ] T064 [US4] Viết combined drift/missing E2E cho REST và MCP, bao gồm incomplete snapshot giữ last-known-good trong `tests/e2e/test_f003_drift_and_missing.py` (SC-006–SC-010)

**Checkpoint**: Catalog ổn định qua rerun và chỉ thay lifecycle khi evidence hoàn chỉnh.

---

## Phase 7: User Story 5 — Track Runs and Browse Catalog (Priority: P2)

**Goal**: Data Engineer theo dõi full run state/result/error, dùng idempotency/concurrency,
lọc/query assets/issues/version/provenance và không thấy secret.

**Independent Test**: Gửi same-key/concurrent requests, rotate config giữa run, inject
partial/cancel/timeout/error rồi query run/assets/issues từ đúng/sai tenant; xác nhận effective
run, pinned versions, filters, safe errors và immutable terminal state.

- [ ] T065 [P] [US5] Viết integration tests cho same-key replay, concurrent start, duplicate worker delivery và pinned config/credential rotation trong `tests/integration/layer1/test_f003_idempotency_concurrency.py` (AC-032, AC-036, FR-SHARED-003–FR-SHARED-004)
- [ ] T066 [P] [US5] Viết operation tests cho STARTING/PARTIAL_SUCCESS/CANCEL_REQUESTED/CANCELLED/TIMED_OUT transitions, finite retry classes và late publication rejection trong `tests/integration/layer1/test_f003_run_states.py` (AC-031, AC-035, FR-SHARED-005–FR-SHARED-006, FR-INV-005)
- [ ] T067 [P] [US5] Viết v3 contract tests cho run summaries/errors, source/type/lifecycle/risk/policy filters, generic issues, provenance và version comparison trong `tests/contract/test_f003_query_api.py` (AC-033–AC-035, FR-SHARED-007)
- [ ] T068 [US5] Mở rộng start-operation idempotency, active-run exclusion và cancellation orchestration trong `src/data_platform/layer1/application/use_cases/start_operation.py` và `src/data_platform/layer1/application/use_cases/cancel_operation.py` (AC-032, FR-SHARED-003–FR-SHARED-005)
- [ ] T069 [US5] Hiện thực partial/cancel/timeout terminal guards, transient/permanent retry mapping và pinned-input completion trong `src/data_platform/layer1/application/use_cases/execute_operation.py`, `src/data_platform/layer1/workers/operation_task.py` và `src/data_platform/layer1/infrastructure/db/repository.py` (AC-031, AC-035–AC-036, FR-INV-004–FR-INV-005)
- [ ] T070 [US5] Mở rộng tenant-scoped query use cases cho run/assets/issues/filters/current version/comparison/provenance trong `src/data_platform/layer1/application/use_cases/queries.py` (AC-033–AC-035, FR-SHARED-007, FR-INV-002)
- [ ] T071 [US5] Hoàn thiện v3 operation cancellation/polling và asset/issue query endpoints cùng redacted error projections trong `src/data_platform/layer1/api/v3/operations.py`, `src/data_platform/layer1/api/v3/assets.py`, `src/data_platform/layer1/contracts/v3/operations.py` và `src/data_platform/layer1/contracts/v3/assets.py` (AC-033–AC-035)
- [ ] T072 [US5] Viết run/query E2E cho idempotency, partial/cancel/timeout, config rotation, provenance, tenant concealment và safe failure output trong `tests/e2e/test_f003_runs_and_queries.py` (AC-032–AC-036, SC-008, SC-010–SC-012)

**Checkpoint**: Full F003 observable qua API hiện có, không cần UI hay operations platform mới.

---

## Phase 8: Polish & Cross-Cutting Validation

**Purpose**: Khóa compatibility, architecture, invariant trực tiếp, demo commands và acceptance
evidence; không thêm hardening/support work ngoài F003.

- [ ] T073 [P] Mở rộng architecture tests để giữ OpenAPI/MCP SDK/fetch ở infrastructure, domain/application framework-free và không có invocation/resource-read port trong `tests/architecture/test_boundaries.py` (FR-MCP-003, FR-INV-003)
- [ ] T074 [P] Thêm focused invariant tests cho credential redaction, tenant concealment, approved reference boundary, malicious metadata inert và zero REST/MCP forbidden calls trong `tests/security/test_f003_core_invariants.py` (FR-INV-001–FR-INV-003, SC-004–SC-005, SC-011)
- [ ] T075 Thêm `f003-fixtures`, independent REST/MCP demo và targeted failure scenarios vào `scripts/dev.py` theo `specs/004-discover-rest-mcp-capabilities/quickstart.md` (SC-001–SC-012)
- [ ] T076 [P] Cập nhật project overview, F003 capability boundary và minimal fixture/demo instructions trong `README.md` và `docs/runbooks/local-development.md` (SC-001, SC-012)
- [ ] T077 Chạy toàn bộ F000–F003 format/lint/type/unit/contract/integration/security/architecture/E2E suites và sửa regression trong `src/`, `tests/` và `scripts/` tới khi quality gates xanh (FR-SHARED-001, SC-001–SC-012)
- [ ] T078 Chạy quickstart hai subflow từ clean fixture state và lưu requirement → acceptance → test cùng expected-vs-actual counters tại `artifacts/f003/acceptance-report.md` (SC-001–SC-012)

---

## Dependencies & Execution Order

### Phase Dependencies

- **Phase 1 — Setup**: Bắt đầu ngay; T002–T004 có thể làm song song với T001.
- **Phase 2 — Foundational**: Phụ thuộc Phase 1 và chặn toàn bộ user stories.
- **US1 (F003A REST)**: Phụ thuộc Foundational; không cần MCP fixture/runtime.
- **US2 (F003B MCP)**: Phụ thuộc Foundational; không cần REST fixture và có thể bắt đầu song
  song với US1 nếu có người thực hiện riêng.
- **US3**: Phụ thuộc US2 vì mở rộng tool observations đã catalog.
- **US4**: Phụ thuộc initial publication của US1 và US2 để nghiệm thu drift cho cả hai; domain
  diff work có thể bắt đầu sau một subflow.
- **US5**: Phụ thuộc Foundational cho run-state work; full E2E/query acceptance phụ thuộc
  US1–US4.
- **Phase 8 — Polish**: Phụ thuộc mọi story trong release scope.

### User Story Dependency Graph

```text
Setup → Foundational ─┬→ US1 (REST) ────────────┐
                      └→ US2 (MCP) → US3 ───────┼→ US4 ─→ US5 ─→ Polish
                                                │
                      Foundational ──────────────┘
```

### Within Each User Story

1. Viết/running tests để xác nhận fail vì capability chưa có.
2. Hoàn thiện domain/config/scope trước adapter và normalization.
3. Hoàn thiện adapter/application trước API wiring.
4. Chạy independent story test và compatibility suite trước checkpoint.

---

## Parallel Opportunities by Story

### Foundational

```text
T006 legacy compatibility || T007 run-state tests || T008 shared metadata tests || T009 contract tests
```

### US1

```text
T021 parser tests || T022 reference tests || T023 identity/scope tests || T024 contract tests
T027 fixtures can proceed beside domain tests
```

### US2

```text
T036 source/scope tests || T037 listing tests || T038 contract tests || T040 fixture server
```

### US3

```text
T049 policy unit tests || T050 API contract tests
```

### US4

```text
T056 fingerprint/diff tests || T062 drift/lifecycle fixtures
```

### US5

```text
T065 idempotency tests || T066 state tests || T067 query contract tests
```

---

## Implementation Strategy

### Fastest Demonstrable Product

1. Hoàn thành Setup + Foundational.
2. Hoàn thành US1 (F003A REST).
3. **STOP AND VALIDATE**: demo register → test → discover → five API operations → provenance,
   business-call count = 0.
4. Nếu cần mốc sớm nhất, đây là MVP độc lập có business output.

### P1 Completion

1. Hoàn thành US2 để catalog MCP resources/templates/tools.
2. Hoàn thành US3 để tool policy có ý nghĩa và default deny.
3. Demo hai subflow độc lập cùng dùng shared catalog.

### Incremental Completion

1. Thêm US4 cho stable rerun, versions, diff và missing.
2. Thêm US5 cho complete run/query/idempotency behavior.
3. Chạy focused Polish gates và quickstart acceptance.

### Scope Guardrails

- Không gọi REST business endpoint, MCP resource read/subscribe, prompt expansion hay tool.
- Không tạo REST/MCP registry, run, asset hoặc version store riêng.
- Không thêm crawler, sync/CDC, UI, human approval workflow, LLM hoặc Layer 2 processing.
- Không tạo production OAuth/IAM/TLS, dashboard, alert, load/HA, broad transport hoặc support
  task; chỉ giữ invariant trực tiếp trong T073–T074.
- Không đổi v1/v2 public behavior, legacy IDs/fingerprints hoặc task-v1 wire shape.
