# Feature Specification: F008 — Layer 2 Intake Bootstrap

**Feature Branch**: `009-layer2-intake-bootstrap` (tên nhánh mong muốn; không có
`before_specify` hook nên bước specify không đổi git branch)

**Feature ID**: `F008`

**Feature Directory**: `specs/009-layer2-intake-bootstrap`

**Created**: 2026-09-28

**Status**: Draft — đã kiểm tra chất lượng đặc tả, sẵn sàng lập plan

**Input**: User description: "F008 Layer 2 Intake Bootstrap (L2-M01); nhận
`layer1.asset.published v1.0` và `ProcessingPlan v1.0` READY; tạo ProcessingRun QUEUED;
không extraction."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

## Feature Overview

F008 là vertical slice đầu tiên của **Module L2-M01 — Processing Intake, Router &
Orchestrator** trên **Layer 2 — Extraction, Cleaning & Enrichment**. Feature kế thừa
repository hiện tại; không khởi tạo lại dự án.

F007 là ranh giới kết thúc Layer 1: công bố metadata đã xác minh, tạo `ProcessingPlan`
schema `1.0` và phát `layer1.asset.published` schema `1.0`. F008 là điểm bắt đầu Layer 2:
cầu nối ổn định từ public handoff đó sang miền xử lý Layer 2.

**Điểm nhấn xuyên suốt:** F007 quyết định metadata nào được công bố. F008 quyết định handoff
nào được nhận, định tuyến và xếp hàng. F008 **không** trích xuất dữ liệu.

Pipeline nghiệp vụ:

1. Nhận event `layer1.asset.published` schema `1.0` từ public event boundary.
2. Kiểm tra contract, identity, tenant và cấm extra field / secret.
3. Đọc đúng `ProcessingPlan` schema `1.0` qua public boundary, không bảng Layer 1.
4. So khớp event với plan; chỉ `READY` + `VERIFIED` được xếp hàng.
5. Chống xử lý trùng (delivery + semantic).
6. Chọn loại workflow được phép (`STRUCTURED_EXTRACTION` cho SQL TABLE/VIEW).
7. Tạo trạng thái xử lý thuộc Layer 2 (`ProcessingRun`).
8. Lưu workflow snapshot bất biến.
9. Đưa run vào `QUEUED`; không `RUNNING`.
10. Cho Data Engineer xem trạng thái qua API Layer 2.

F008 MUST tạo khung đủ chắc để F009 bổ sung PostgreSQL extraction mà không phá contract,
đổi data ownership hoặc viết lại intake.

Khi tài liệu high-level và runtime khác nhau, **contract đã triển khai trong repository là
baseline**. F008 MUST NOT thêm trường vào event hoặc ProcessingPlan v1.0 để “khớp tài liệu”.

### Business Outcome

Một event `layer1.asset.published` schema `1.0` hợp lệ, tham chiếu `ProcessingPlan` schema
`1.0` hợp lệ và `READY`, MUST tạo đúng một `ProcessingRun` hiệu lực trong Layer 2.

Run MUST:

- Thuộc đúng tenant.
- Giữ nguyên `correlation_id` từ Layer 1.
- Tham chiếu đúng event, asset và ProcessingPlan.
- Có workflow snapshot bất biến.
- Được định tuyến sang loại workflow phù hợp.
- Kết thúc intake ở `QUEUED`.
- Chưa truy cập raw data và chưa thực thi extraction.
- Có thể xem qua API trạng thái Layer 2.

Khi cùng event hoặc cùng ProcessingPlan version được giao lại, hệ thống MUST trả cùng
effective run và MUST NOT tạo run, workflow snapshot hoặc outbox command nghiệp vụ trùng.

### Delivery Focus

Lần specify này ưu tiên **cầu nối F007 → F008** và **intake an toàn**:

- Consumer strict cho event v1.0 đã triển khai.
- Đọc plan qua public boundary (`GET /api/v7/processing-plans/{plan_id}` hoặc mapping
  composition-root qua cùng public DTO).
- Hai lớp idempotency: `(tenant_id, event_id)` và
  `(tenant_id, processing_plan_id, processing_plan_version)`.
- Fail closed trước mọi source access.
- Route P1 chỉ `STRUCTURED_EXTRACTION` cho SQL TABLE/VIEW, `source_type` `POSTGRESQL`.
- Namespace dữ liệu và migration Layer 2 riêng.
- E2E đi qua public event boundary, không chỉ gọi use case nội bộ.

Safety nghiệp vụ **không được cắt**: tenant isolation, no-secret, không import nội bộ xuyên
layer, không “latest plan”, không queue khi chưa `VERIFIED`/`READY`, không duplicate run.

Chi tiết giao dịch, adapter broker và mapping in-process so với đọc public API MUST được
chốt ở `/plan`. Spec chỉ khóa **kết quả** và **ranh giới**.

### Actors

- **Layer 1 Publisher**: sở hữu publication, ProcessingPlan và `layer1.asset.published`.
  Chỉ phát event sau catalog thành công và plan `READY`. MUST NOT gọi domain, repository
  hoặc use case nội bộ Layer 2.
- **Layer 2 Intake Consumer**: nhận event từ public event boundary; validate; đọc plan qua
  public boundary; tạo hoặc deduplicate `ProcessingRun`. MUST NOT đọc bảng `layer1_catalog`.
  MUST NOT import Layer 1 domain, application, infrastructure, repository hoặc ORM.
- **Data Engineer**: xem `ProcessingRun` thuộc tenant được cấp quyền; xem identity, route,
  timestamps và lỗi đã redact. MUST NOT xem credential, raw source data hoặc dữ liệu nhạy
  cảm không cần thiết.
- **Platform Operator**: theo dõi event bị từ chối, lỗi tạm, hết retry và dead-letter; chạy
  fixture/demo có kiểm soát. MUST NOT sửa trực tiếp trạng thái run trong kho dữ liệu.
- **Monitoring/Control Plane**: quan sát intake accepted / deduplicated / blocked / failed
  (kế thừa nền tảng). MUST NOT tự thay đổi metadata Layer 1 hoặc run Layer 2.

### Boundary and Ownership

| Bên | Làm | Không làm |
|-----|-----|-----------|
| **F007 / L1-M09** | Publication, ProcessingPlan, `layer1.asset.published` | Intake Layer 2, extraction |
| **F008 / L2-M01** | Nhận event, đọc plan public, idempotency, route, run `QUEUED`, status API | Extraction, query nguồn, sửa plan |
| **F009 (sau)** | Structured extraction PostgreSQL | Viết lại intake hay ownership |

Layer 1 tiếp tục sở hữu: publication, catalog projection/reference, ProcessingPlan, Layer 1
outbox, asset metadata và verified annotation.

Layer 2 sở hữu: inbox event đã nhận, `ProcessingRun`, `WorkflowSnapshot`, `StepRun` do
Layer 2 tạo (nếu slice cần), Layer 2 outbox command/event, lỗi, audit và processing status
Layer 2.

F008 MUST NOT ghi bảng Layer 1, sửa ProcessingPlan hay catalog reference, tạo join
cross-layer như dependency lâu dài, dùng ORM Layer 1 trong Layer 2, hay đưa business logic
Layer 2 vào `shared`.

## Problem Statement

Sau F007, Layer 2 chưa có consumer có kiểm soát. Nếu intake đọc bảng nội bộ Layer 1, bỏ qua
so khớp identity, hoặc tạo run mới mỗi lần broker giao lại, hệ thống sẽ xử lý sai tenant,
sai version, hoặc chạy extraction trùng. Nếu intake tự “chọn plan mới hơn” hoặc queue khi
plan chưa `READY` / chưa `VERIFIED`, Layer 2 sẽ chạy trên metadata không còn hiệu lực.

F008 đóng khoảng trống đó: chỉ nhận public contract v1.0, chỉ xếp hàng SQL đã tin cậy, và
để lại khung F009 mà không phá ranh giới.

## User Scenarios & Testing *(mandatory)*

Mã truy vết: `F008/US1`, `F008/FR-EVT-001`, `F008/AC-001`.

### User Story 1 - Tiếp nhận handoff hợp lệ từ F007 (Priority: P1)

**ID**: US1

Là Layer 2 Intake Consumer, tôi muốn nhận `layer1.asset.published` schema `1.0`, đọc đúng
`ProcessingPlan` schema `1.0`, xác minh identity và tạo `ProcessingRun` để Layer 2 bắt đầu
workflow có kiểm soát.

**Why this priority**: Đây là giá trị cốt lõi của L2-M01 và điều kiện tiên quyết của F009.

**Independent Test**: Fixture SQL TABLE, trust `VERIFIED`, plan `READY`, processor
`STRUCTURED_EXTRACTION`. Sau intake: đúng một run `QUEUED`, đúng một workflow snapshot bất
biến, `correlation_id` giữ nguyên, 0 lần gọi source adapter hoặc extractor.

**Acceptance Scenarios**:

1. **F008-AC-001 — Valid intake.** Given SQL TABLE event v1.0 hợp lệ và plan v1.0 `READY`,
   `VERIFIED`, có `STRUCTURED_EXTRACTION`, When F008 xử lý event, Then tạo đúng một
   `ProcessingRun` và `WorkflowSnapshot`, run đạt `QUEUED`, giữ `correlation_id`, không gọi
   source adapter (`L2-M01-BR01/BR03/BR05/BR06`).

---

### User Story 2 - Redelivery không tạo kết quả trùng (Priority: P1)

**ID**: US2

Là Platform Operator, tôi muốn event bị giao lại hoặc xử lý đồng thời vẫn quy về cùng
effective run để hệ thống chịu at-least-once delivery.

**Why this priority**: Exactly-once-effective là điều kiện tin cậy trước F009.

**Independent Test**: Gửi cùng event hai lần tuần tự; gửi cùng event đồng thời; gửi hai
`event_id` khác nhau cùng tenant, plan ID và plan version. Mỗi trường hợp: một effective
`ProcessingRun`, một workflow snapshot, một internal outbox command. Lần sau trả
`DEDUPLICATED` hoặc tham chiếu run đã có.

**Acceptance Scenarios**:

1. **F008-AC-002 — Sequential redelivery.** Given event đã tạo run, When cùng event được
   gửi lại, Then trả cùng run và không tạo thêm run, snapshot hoặc outbox command
   (`L2-M01-BR04`).
2. **F008-AC-003 — Concurrent redelivery.** Given nhiều consumer xử lý cùng event đồng thời,
   When giao dịch hoàn tất, Then chỉ một effective run; các consumer còn lại nhận kết quả
   deduplicated (`L2-M01-BR04`).
3. **F008-AC-004 — Semantic duplicate.** Given hai `event_id` khác nhau cùng tenant, plan ID
   và plan version, When cả hai được xử lý, Then chỉ một effective run (`L2-M01-BR04`).
4. **F008-AC-005 — Tampered duplicate.** Given cùng tenant và `event_id` nhưng payload hash
   khác, When event thứ hai được xử lý, Then `L2_IDEMPOTENCY_CONFLICT`, security audit, không
   đổi run đã có (`L2-M01-BR02/BR04`).
5. **F008-AC-016 — Crash after commit before acknowledgment.** Given consumer đã commit
   run/snapshot/outbox nhưng crash trước acknowledgment, When broker redeliver, Then trả
   effective run đã có, không duplicate (`L2-M01-BR04`).

---

### User Story 3 - Fail closed với handoff không hợp lệ (Priority: P1)

**ID**: US3

Là Security/Platform Operator, tôi muốn event hoặc plan không hợp lệ bị chặn trước khi truy
cập nguồn để tránh xử lý sai tenant, sai version hoặc dữ liệu không còn hiệu lực.

**Why this priority**: Fail closed bảo vệ tenant, integrity và không kích hoạt extraction.

**Independent Test**: Phủ unsupported schema; mismatch tenant/asset/version/plan/catalog;
plan `DRAFT`/`BLOCKED`/`STALE`/`SUPERSEDED`; trust không `VERIFIED`; processor chưa hỗ trợ;
extra field trên event; secret canary. 0 trường hợp gọi source adapter hoặc extraction.

**Acceptance Scenarios**:

1. **F008-AC-006 — Contract version rejection.** Given event hoặc plan có `schema_version`
   chưa hỗ trợ, When validate, Then `L2_SCHEMA_VERSION_UNSUPPORTED` trước source access;
   không tự hạ version (`L2-M01-BR02`).
2. **F008-AC-007 — Identity mismatch.** Given event và plan khác `tenant_id`, `asset_id`,
   `asset_version`, `processing_plan_version` hoặc catalog reference, When validate, Then
   blocked với mã lỗi tương ứng, không queue extraction (`L2-M01-BR02`).
3. **F008-AC-008 — Plan lifecycle block.** Given plan `DRAFT`, `BLOCKED`, `STALE` hoặc
   `SUPERSEDED`, When intake, Then không tạo queued workflow và không chọn plan thay thế
   (`L2-M01-BR02/BR05`).
4. **F008-AC-009 — Trust block.** Given plan/event có `trust_state` khác `VERIFIED`, When
   intake, Then `BLOCKED` theo policy F008 (`L2-M01-BR05`).
5. **F008-AC-010 — Unsupported processor.** Given contract hợp lệ nhưng plan chỉ yêu cầu
   processor ngoài F008 P1, When route, Then run `BLOCKED` với `L2_PROCESSOR_UNSUPPORTED`;
   contract không bị báo malformed (`L2-M01-BR05`).
6. **F008-AC-014 — Secret rejection.** Given event hoặc plan chứa forbidden secret
   key/canary, When validate hoặc ghi telemetry, Then input bị chặn; canary không xuất hiện
   trong persistence, log, event, audit hoặc API (`L2-M01-BR02`).

---

### User Story 4 - Phục hồi khi đọc plan lỗi tạm thời (Priority: P1)

**ID**: US4

Là Platform Operator, tôi muốn lỗi tạm thời khi đọc ProcessingPlan được retry hữu hạn mà
không tạo duplicate run.

**Why this priority**: Event có thể tới trước khi plan đọc được; retry mù với lỗi vĩnh viễn
sẽ khuếch đại sai.

**Independent Test**: Lần đọc plan đầu timeout hoặc không sẵn sàng; phân loại
`L2_PLAN_READ_UNAVAILABLE` là transient; retry giới hạn, giữ event/correlation; khi đọc
được chỉ một run; hết budget → lỗi/dead-letter chẩn đoán được; không retry mù với thiếu
quyền, không tìm thấy, contract error hoặc tenant mismatch.

**Acceptance Scenarios**:

1. **F008-AC-011 — Transient plan read recovery.** Given lần đọc plan đầu timeout hoặc tạm
   không sẵn sàng, When retry policy chạy, Then retry hữu hạn; nếu dependency phục hồi thì
   chỉ một run (`L2-M01-BR03/BR04`).
2. **F008-AC-012 — Permanent plan read error.** Given plan read trả không được phép, không
   tìm thấy, hoặc response contract sai, When classify error, Then không retry mù; lưu error
   đã redact (`L2-M01-BR02/BR03`).

---

### User Story 5 - Xem trạng thái run an toàn (Priority: P1)

**ID**: US5

Là Data Engineer, tôi muốn xem `ProcessingRun` để biết handoff đã được nhận, định tuyến hay
bị chặn.

**Why this priority**: Quan sát được là điều kiện vận hành và demo; conceal cross-tenant.

**Independent Test**: Tenant đúng đọc được run; response có run ID, plan/asset reference,
status, route summary, `correlation_id`, timestamps, error đã redact; tenant khác nhận
không tìm thấy (conceal); không raw payload, credential hoặc secret.

**Acceptance Scenarios**:

1. **F008-AC-013 — Tenant-isolated status.** Given run thuộc tenant A, When tenant B gọi
   status, Then không tìm thấy và không lộ run tồn tại (`L2-M01-BR08`).
2. Bổ sung US5: Given intake `QUEUED` hoặc `BLOCKED` thuộc tenant đúng, When Data Engineer
   đọc status, Then trạng thái phản ánh đúng kết quả intake, giữ `correlation_id`, không
   chứa raw event, `raw_reference` nhạy cảm dùng được, hay secret (`L2-M01-BR08`).

---

### User Story 6 - Cầu nối F007 đến F008 chạy end-to-end (Priority: P1)

**ID**: US6

Là Platform Operator, tôi muốn event từ F007 đi qua outbox/public event boundary đến F008
consumer mà không gọi trực tiếp domain Layer 2.

**Why this priority**: Handoff chỉ hoàn tất khi có E2E qua public boundary.

**Independent Test**: Gold publication F007 cho SQL asset → plan `READY` +
`layer1.asset.published` → chuyển qua integration boundary → một run `QUEUED`; Layer 1 không
import Layer 2; Layer 2 không import package nội bộ Layer 1; `correlation_id` xuyên
publication, event, inbox, run và API status.

**Acceptance Scenarios**:

1. **F008-AC-015 — End-to-end F007 handoff.** Given F007 hoàn thành gold SQL publication,
   When publication outbox delivery chạy, Then F008 nhận public event, tạo một run `QUEUED`,
   giữ cùng `correlation_id`, 0 cross-layer internal import (`L2-M01-BR01/BR08`).
2. **F008-AC-017 — Immutable snapshot.** Given run đã `PLANNED`, When cấu hình workflow bên
   ngoài đổi, Then snapshot run cũ không đổi (`L2-M01-BR06`).

---

### Edge Cases

- Event tới trước khi ProcessingPlan đọc được: coi `L2_PLAN_READ_UNAVAILABLE`, retry hữu
  hạn; không tạo queued run cho đến khi plan đọc được và hợp lệ.
- Event giao lại sau khi run đã `QUEUED`: delivery/semantic dedup; trả run hiện có.
- Hai event khác nhau cùng plan version đến đồng thời: một effective run (semantic key).
- Cùng `event_id` nhưng nội dung khác: `L2_IDEMPOTENCY_CONFLICT`; không sửa run.
- ProcessingPlan bị `SUPERSEDED` sau khi event phát nhưng trước lúc intake đọc: không queue;
  không chọn plan mới hơn; `L2_PLAN_NOT_READY`.
- Event `trust_state` khác plan `trust_state`: fail closed, `L2_CONTRACT_INVALID` (integrity
  handoff); không “ưu tiên” một phía. Nếu hai bên khớp nhưng không `VERIFIED`:
  `L2_TRUST_STATE_BLOCKED`.
- Event `catalog_ref` khác `plan.catalog_ref.catalog_fqn`: `L2_CATALOG_REFERENCE_MISMATCH`.
- Plan có nhiều `recommended_processors`: nếu có `STRUCTURED_EXTRACTION` và asset SQL
  TABLE/VIEW + `POSTGRESQL`, F008 P1 chọn đúng route đó, ghi toàn bộ recommendation vào
  snapshot, không thực thi processor khác. Nếu không có `STRUCTURED_EXTRACTION`:
  `L2_PROCESSOR_UNSUPPORTED`, không malformed.
- Processor hợp lệ trên contract nhưng F008 chưa hỗ trợ (chỉ `DOCUMENT_EXTRACTION` /
  `API_EXTRACTION` / `MCP_RETRIEVAL`): `BLOCKED` + `L2_PROCESSOR_UNSUPPORTED`.
- Plan response có unknown field: consumer public DTO MUST fail closed (không silently
  ignore); không nới event v1.0.
- `plan_fingerprint` malformed (không đúng 64 hex): `L2_PLAN_FINGERPRINT_INVALID`; không
  so fingerprint với event (event v1.0 không có trường này).
- Consumer crash trước commit: broker redeliver; intake chạy lại như lần đầu.
- Consumer crash sau commit trước ack: AC-016.
- Outbox Layer 2 publish lỗi sau commit: phục hồi bằng outbox/redelivery nội bộ Layer 2;
  không tạo run thứ hai.
- Tenant bị xóa hoặc access thu hồi giữa plan read và status query: status MUST conceal
  (không tìm thấy); không lộ payload.
- `correlation_id` hợp lệ trùng với run khác: không dùng làm khóa uniqueness; vẫn persist
  đúng giá trị từ event hiện tại.
- Unique conflict do concurrent intake: quy về cùng effective run, không `L2_INTERNAL_ERROR`
  nếu nghiệp vụ đã có run.
- Layer 1 trả lỗi tạm rồi lỗi vĩnh viễn: classify theo lần quan sát hiện tại; hết retry
  transient thì dead-letter; lỗi vĩnh viễn không tiếp tục retry mù.
- Log/error chứa secret canary: fail test bảo mật; MUST redact/block.
- Migration Layer 2 chạy một phần hoặc head không khớp: lifecycle MUST báo chính xác từng
  namespace (Foundation, Layer 1, Layer 2); không thay head cũ bằng head Layer 2.

## Requirements *(mandatory)*

### Inbound contracts (baseline runtime)

Consumer MUST hỗ trợ **chính xác** event schema `1.0` đã triển khai. Trường bắt buộc:

- `event_id` (UUID)
- `event_type` = `layer1.asset.published`
- `schema_version` = `1.0`
- `occurred_at` (timestamp có timezone)
- `correlation_id` (UUID)
- `producer` = `data-platform-api`
- `tenant_id`
- `asset_id` (UUID)
- `asset_version` (integer ≥ 1)
- `trust_state`
- `catalog_ref` (chuỗi catalog FQN)
- `processing_plan_id` (UUID)
- `processing_plan_version` (integer ≥ 1)

Event MUST strict: extra field bị từ chối. F008 MUST NOT thêm vào event v1.0:
`plan_fingerprint`, `idempotency_key`, raw data, credential, hay secret reference dùng được
trực tiếp. F008 MUST NOT consume `catalog.publication_succeeded` như intake Layer 2.

F008 đọc plan bằng `processing_plan_id` qua public boundary hiện có:

`GET /api/v7/processing-plans/{plan_id}`

hoặc mapping composition-root **cùng** public DTO. Runtime view hiện có (baseline, không
suy diễn field high-level thiếu):

- `processing_plan_id`, `processing_plan_version`, `schema_version`, `tenant_id`
- `asset_id`, `asset_version`, `asset_type`, `trust_state`
- `catalog_ref.external_id`, `catalog_ref.catalog_fqn`, `catalog_ref.catalog_kind`,
  `catalog_ref.external_version`, `catalog_ref.etag`
- `created_at`, `correlation_id`, `plan_fingerprint`, `status`
- `source_id`, `source_type`, `raw_reference`
- `recommended_processors`, `pii_summary`, `quality_gates`

F008 MUST NOT giả định runtime v1.0 đã có `allowed_processors`, `denied_processors`,
`maximum_bytes`, `retention`, `data_residency`. JSON Schema F007 có một số field tùy chọn
(`handling_policy`, `content_type`, …) **không** nằm trên HTTP view hiện tại; F008 MUST
không bắt buộc chúng. Field policy mới MUST là contract version hoặc feature riêng.

`plan_fingerprint` là identifier toàn vẹn do producer trả về: validate định dạng
64 hex, persist vào snapshot, contract test bảo vệ giá trị producer. F008 MUST NOT so
fingerprint giữa event và plan, MUST NOT import hàm fingerprint Layer 1 domain. Recompute
chỉ khi thuật toán canonicalization đã là public contract có fixture producer–consumer.

### Identity reconciliation

Trước khi tạo run hiệu lực, F008 MUST xác nhận:

- Cùng `tenant_id`, `asset_id`, `asset_version`, `processing_plan_id`,
  `processing_plan_version`.
- Event `catalog_ref` bằng `plan.catalog_ref.catalog_fqn`.
- Cùng `trust_state` trên event và plan.
- `schema_version` event và plan đều được hỗ trợ (`1.0`).
- `plan.status` = `READY` mới được queue.
- `plan_fingerprint` định dạng hợp lệ.
- Plan không chứa secret / forbidden key.
- Processor recommendation được F008 P1 định tuyến (hoặc `BLOCKED` rõ ràng).

MUST NOT suy diễn “latest plan”, MUST NOT tự thay plan version khác event.

### Functional Requirements

#### Contract intake

- **FR-EVT-001**: Chỉ nhận `layer1.asset.published` với `schema_version` `1.0`. Version khác
  MUST `L2_SCHEMA_VERSION_UNSUPPORTED`. (`L2-M01-BR01/BR02`, AC-006)
- **FR-EVT-002**: Validation MUST strict; MUST NOT silently ignore extra field.
  (`L2-M01-BR02`, US3)
- **FR-EVT-003**: `occurred_at` MUST timezone-aware; thiếu timezone MUST
  `L2_CONTRACT_INVALID`. (`L2-M01-BR02`)
- **FR-EVT-004**: Message MUST NOT mang payload lớn, raw data hoặc credential.
  (`L2-M01-BR02`, AC-014)

#### ProcessingPlan resolution

- **FR-PLAN-001**: Đọc plan qua public boundary / port tương đương; MUST NOT đọc bảng
  Layer 1; MUST NOT import Layer 1 domain/application/infrastructure/repository.
  (`L2-M01-BR03`, AC-015)
- **FR-PLAN-002**: Kiểm tra plan ID và version đúng event; MUST NOT chọn plan mới hơn.
  (`L2-M01-BR02`, AC-007/AC-008)
- **FR-PLAN-003**: Chỉ `status` `READY` và `trust_state` `VERIFIED` được queue. `DRAFT`,
  `BLOCKED`, `STALE`, `SUPERSEDED` MUST không queue. `PROVISIONAL`, `STALE`, `REJECTED`,
  `DEPRECATED` MUST không tự chạy. (`L2-M01-BR05`, AC-008/AC-009)
- **FR-PLAN-004**: Plan không tìm thấy MUST `L2_PLAN_NOT_FOUND` (vĩnh viễn, không retry mù).
  (`L2-M01-BR03`, AC-012)
- **FR-PLAN-005**: `schema_version` plan không hỗ trợ MUST
  `L2_SCHEMA_VERSION_UNSUPPORTED`. (`L2-M01-BR02`, AC-006)
- **FR-PLAN-006**: Fingerprint malformed MUST `L2_PLAN_FINGERPRINT_INVALID`. (`L2-M01-BR02`)

#### Idempotency and atomicity

- **FR-IDEM-001**: Delivery uniqueness theo `(tenant_id, event_id)`. (`L2-M01-BR04`,
  AC-002/AC-003/AC-016)
- **FR-IDEM-002**: Semantic uniqueness theo `(tenant_id, processing_plan_id,
  processing_plan_version)`. (`L2-M01-BR04`, AC-004)
- **FR-IDEM-003**: Cùng `event_id` cùng payload MUST deduplicate. Cùng `event_id` khác
  payload hash MUST `L2_IDEMPOTENCY_CONFLICT`, audit security, không tạo run mới.
  (`L2-M01-BR04`, AC-005)
- **FR-IDEM-004**: Concurrent delivery MUST cùng kết quả nghiệp vụ. (`L2-M01-BR04`, AC-003)
- **FR-ATOM-001**: Với intake hợp lệ, tạo `ProcessingRun`, `WorkflowSnapshot`, `StepRun` nếu
  slice cần, internal outbox command, và trạng thái inbox MUST exactly-once-effective; không
  trạng thái nửa vời làm mất event hoặc duplicate run. (`L2-M01-BR04/BR06`)
- **FR-ATOM-002**: MUST NOT phát lệnh broker trước khi thay đổi trạng thái bền vững được
  xác nhận. MUST NOT giữ giao dịch kho dữ liệu mở trong lúc gọi public plan boundary hoặc
  phụ thuộc ngoài. Trình tự chi tiết thuộc `/plan`. (`L2-M01-BR03/BR04`)

#### Routing and snapshot

- **FR-ROUTE-001**: Routing MUST deterministic. F008 P1 chỉ queue `STRUCTURED_EXTRACTION`
  cho SQL `TABLE`/`VIEW` với `source_type` `POSTGRESQL`. (`L2-M01-BR05`, AC-001)
- **FR-ROUTE-002**: Route MUST NOT tự sinh tên processor. (`L2-M01-BR05`)
- **FR-ROUTE-003**: Processor chưa hỗ trợ MUST `BLOCKED` + `L2_PROCESSOR_UNSUPPORTED`; không
  coi contract malformed. Processor bị thu hồi theo policy hiện tại MUST
  `L2_PROCESSOR_REVOKED` cho intake mới; snapshot run cũ không đổi. (`L2-M01-BR05`, AC-010)
- **FR-ROUTE-004**: Router MUST NOT gọi processor thực; MUST NOT đọc `raw_reference` để
  kết nối nguồn; MUST NOT chạy query. (`L2-M01-BR05`, AC-001)
- **FR-SNAP-001**: Snapshot bất biến sau `PLANNED`. Tối thiểu: run ID, event ID, plan
  ID/version, `plan_fingerprint`, asset ID/version/type, route/processor capability,
  workflow definition version, policy/configuration version áp dụng, `correlation_id`,
  thời điểm tạo. MUST NOT lưu raw data hoặc credential. (`L2-M01-BR06`, AC-017)

#### Run status

- **FR-STATE-001**: Trạng thái F008 tối thiểu: `RECEIVED`, `VALIDATING`, `PLANNED`,
  `QUEUED`, `BLOCKED`, `FAILED`. `CANCELLED` được phép nếu hủy trước execution; P1 không
  bắt buộc API hủy công khai. (`L2-M01-BR06`)
- **FR-STATE-002**: F008 MUST NOT chuyển `RUNNING` (extraction chưa tồn tại). (`L2-M01-BR06`)
- **FR-STATE-003**: Trạng thái terminal MUST NOT đảo bằng cập nhật trực tiếp.
  (`L2-M01-BR06`)

#### Retry

- **FR-RETRY-001**: Delivery layer chỉ retry lỗi vận chuyển hoặc phụ thuộc tạm.
  (`L2-M01-BR03`, AC-011)
- **FR-RETRY-002**: Contract, tenant, permission, policy, status, unsupported processor,
  integrity mismatch MUST NOT auto-retry. (`L2-M01-BR02`, AC-012)
- **FR-RETRY-003**: Retry hữu hạn, có attempt count và exhaustion (dead-letter chẩn đoán
  được). Retry MUST NOT tạo thêm run hoặc snapshot. (`L2-M01-BR04`, AC-011)

#### Status API

- **FR-API-001**: Public status baseline: `GET /api/v1/layer2/runs/{run_id}`. Tenant-scoped;
  tenant khác MUST không tìm thấy (conceal). (`L2-M01-BR08`, AC-013)
- **FR-API-002**: Error envelope ổn định; message redact; không raw event payload, không
  secret, không `raw_reference` dùng được như credential. Giữ `correlation_id`.
  (`L2-M01-BR08`, US5)
- **FR-API-003**: Event consumer là production entrypoint chính. Public
  `POST /api/v1/layer2/runs` không thuộc P1. Quản trị/test nếu có MUST P2 hoặc nội bộ, bắt
  buộc khóa idempotency, dùng cùng intake use case — không luồng nghiệp vụ thứ hai.
  (`L2-M01-BR01`)

#### Bridge F007 → F008

- **FR-BRIDGE-001**: Giữ nguyên event schema `layer1.asset.published` `1.0`. Tái sử dụng
  hàng đợi nền tảng và một đơn vị triển khai với hai process role API/worker hiện có.
  MUST NOT thêm bus sự kiện hay đơn vị triển khai mới trong F008. (`L2-M01-BR01`, AC-015)
- **FR-BRIDGE-002**: Layer 1 MUST NOT import Layer 2. Layer 2 MUST NOT import module nội bộ
  Layer 1. Producer chỉ phát public event. Consumer chỉ deserialize contract rồi gọi intake
  use case Layer 2. Composition root MAY biết cả hai để wiring. (`L2-M01-BR01`, AC-015)
- **FR-BRIDGE-003**: Nếu đọc plan in-process, dữ liệu MUST đi qua public DTO rồi map sang
  mô hình Layer 2 sở hữu. MUST NOT dùng HTTP loopback chỉ để né dependency nếu mapping
  composition-root qua public contract đủ; quyết định cuối thuộc `/plan`. (`L2-M01-BR03`)
- **FR-BRIDGE-004**: Failure sau commit Layer 1 trước consumer ack MUST phục hồi qua
  outbox/redelivery. Demo F008 MUST có ít nhất một E2E qua public event boundary.
  (`L2-M01-BR01/BR04`, AC-015/AC-016)

#### Ownership, package, migration (kết quả bắt buộc cho `/plan`)

Các ràng buộc dưới đây là **ranh giới repository**, không phải thuật toán hay tên class
trong FR nghiệp vụ.

- **FR-OWN-001**: Dữ liệu Layer 2 MUST nằm schema đề xuất `layer2_processing`, không trong
  `layer1_catalog`. (`Constitution IV`)
- **FR-MIG-001**: Namespace migration riêng: cấu hình Alembic Layer 2, thư mục
  `migrations/layer2`, revision ban đầu `f008_0001_layer2_intake`, bảng version
  `alembic_version_layer2`. MUST NOT nối vào revision chain Layer 1. (`Constitution IV`)
- **FR-MIG-002**: Lifecycle local MUST migrate và báo head đúng từng namespace Foundation,
  Layer 1, Layer 2; không thay head cũ bằng head Layer 2. `/plan` MUST xem xét image,
  lệnh migrate/status, health/build identity, integration test migration. (`F000` reuse)
- **FR-ARCH-001**: F008 MUST mở sibling package `src/data_platform/layer2` chỉ với khu vực
  intake cần: `domain`, `application`, `application/ports`, `application/use_cases`,
  `contracts`, `infrastructure/db`, `infrastructure/messaging`, `infrastructure/layer1`,
  `api/v1`, `workers`. MUST NOT tạo package rỗng extraction/cleaning/entities/enrichment/
  knowledge/review/publication/ML. (`Constitution I/II/XV`)
- **FR-ARCH-002**: Dependency `api/workers → application → domain`; infrastructure triển khai
  port; domain/application không phụ thuộc framework hạ tầng. Layer 2 chỉ được import
  `data_platform.layer1.contracts` nếu cần public DTO. `ARCH005_CROSS_LAYER_PUBLIC_CONTRACT_ONLY`
  MUST tiếp tục pass. Chỉ composition root được wiring concrete. (`Constitution II/III`)

#### Security and observability

- **FR-SEC-001**: 0 credential trong event, bản sao plan, run, snapshot, outbox, log, trace,
  audit, API. Phát hiện forbidden key đệ quy (`password`, `token`, `api_key`, `secret`,
  `credential`, `bearer`, `refresh_token`, `private_key`, `secret_ref`). (`Constitution X`,
  AC-014)
- **FR-SEC-002**: `tenant_id` nằm trong khóa aggregate, lookup và uniqueness. Cross-tenant
  lookup conceal. (`Constitution X`, AC-013)
- **FR-SEC-003**: `raw_reference` chỉ opaque khi cần; F008 MUST NOT dereference. (`AC-001`)
- **FR-SEC-004**: MUST NOT log toàn bộ event hoặc ProcessingPlan; MUST NOT log `pii_summary`
  như giá trị nghiệp vụ thô. Integrity mismatch MUST audit. (`Constitution X/XIII`)
- **FR-SEC-005**: 0 agent, LLM, tool invocation, MCP tool execution trong F008.
  (`Constitution VIII/IX`)
- **FR-OBS-001**: Mỗi intake accepted / deduplicated / blocked / failed MUST truy vết được
  bằng tenant, event ID, run ID nếu có, plan ID/version, asset ID/version, `correlation_id`,
  state, duration, attempt, `error_code`. (`Constitution XIII`, `L2-M01-BR08`)
- **FR-OBS-002**: Metrics tối thiểu: intake received/accepted/deduplicated/blocked/failed;
  plan read latency; validation latency; transient retry count; retry exhausted; queue wait;
  run count theo state. Ngưỡng số học không gate P1. (`L2-M01-BR08`)
- **FR-OBS-003**: `correlation_id` Layer 1 MUST xuyên event, inbox, run, snapshot, outbox
  task, log và API. (`Constitution XIII`, AC-001/AC-015)

#### Errors

- **FR-ERR-001**: Catalog lỗi dưới đây MUST có trigger, retryability và outcome quan sát
  được; client/operator nhận mã ổn định, không lộ payload, credential, chi tiết kho dữ liệu,
  stack trace hoặc secret endpoint. (`L2-M01-BR02/BR08`)

### Error catalog

| Code | Nhóm | Trigger (tóm tắt) | Retry |
|------|------|-------------------|-------|
| `L2_CONTRACT_INVALID` | Permanent validation | Extra field, timestamp naive, producer/type sai, trust event≠plan, payload không schema | Không |
| `L2_SCHEMA_VERSION_UNSUPPORTED` | Permanent validation | `schema_version` event hoặc plan ≠ `1.0` được hỗ trợ | Không |
| `L2_TENANT_MISMATCH` | Integrity/security | Event vs plan khác tenant | Không |
| `L2_ASSET_ID_MISMATCH` | Integrity | Khác `asset_id` | Không |
| `L2_ASSET_VERSION_MISMATCH` | Integrity | Khác `asset_version` | Không |
| `L2_PLAN_VERSION_MISMATCH` | Integrity | Khác `processing_plan_version` | Không |
| `L2_CATALOG_REFERENCE_MISMATCH` | Integrity | Event FQN ≠ `plan.catalog_ref.catalog_fqn` | Không |
| `L2_PLAN_NOT_FOUND` | Permanent | Plan không tồn tại trong tenant | Không |
| `L2_PLAN_NOT_READY` | Policy | `DRAFT`/`BLOCKED`/`STALE`/`SUPERSEDED` | Không |
| `L2_TRUST_STATE_BLOCKED` | Policy | Khớp nhau nhưng không `VERIFIED` | Không |
| `L2_PLAN_FINGERPRINT_INVALID` | Permanent validation | Fingerprint không 64 hex | Không |
| `L2_PROCESSOR_UNSUPPORTED` | Policy | Recommendation không có route P1 | Không |
| `L2_PROCESSOR_REVOKED` | Policy | Processor từng hợp lệ, policy hiện thu hồi | Không |
| `L2_PLAN_READ_UNAVAILABLE` | Transient dependency | Timeout / tạm không sẵn sàng khi đọc plan | Có, hữu hạn |
| `L2_IDEMPOTENCY_CONFLICT` | Integrity/security | Cùng `event_id` khác payload hash | Không |
| `L2_INTERNAL_ERROR` | Internal | Lỗi không phân loại được | Theo nền tảng, không tạo duplicate |

Phân biệt: permanent validation; policy block; integrity/security; transient dependency;
internal. `L2_PLAN_NOT_READY` và `L2_TRUST_STATE_BLOCKED` là policy, không malformed
contract nếu schema đúng.

### Key Entities

- **InboxEvent**: bản ghi Layer 2 về một lần nhận `layer1.asset.published`; khóa
  `(tenant_id, event_id)`; payload hash; trạng thái xử lý inbox.
- **ProcessingRun**: đơn vị xử lý hiệu lực; khóa semantic
  `(tenant_id, processing_plan_id, processing_plan_version)`; state machine F008; tham chiếu
  event/plan/asset; `correlation_id`.
- **WorkflowSnapshot**: bản chụp bất biến sau `PLANNED`; fingerprint plan; route; version
  workflow/policy.
- **StepRun** (nếu slice cần): bước đã lên kế hoạch, chưa `RUNNING`.
- **Layer2OutboxCommand**: lệnh nội bộ (ví dụ xếp hàng structured extraction) sau intake
  thành công; F008 không thực thi extractor.
- **PlanReadView**: bản sao Layer 2-owned của public ProcessingPlan DTO, không phải ORM
  Layer 1.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% fixture SQL `READY` hợp lệ tạo đúng một run `QUEUED`.
- **SC-002**: 0 duplicate run, snapshot và logical outbox command trong test redelivery tuần
  tự hoặc đồng thời.
- **SC-003**: 100% fixture mismatch / version / status / policy bị chặn trước source access.
- **SC-004**: 0 lần gọi source adapter hoặc extractor trong toàn bộ F008.
- **SC-005**: 100% run accepted giữ nguyên `correlation_id` từ Layer 1.
- **SC-006**: 100% public contract test giữa F007 producer và F008 consumer pass.
- **SC-007**: 0 cross-layer internal import.
- **SC-008**: 0 credential hoặc secret canary trong persistence, log, event, audit, response.
- **SC-009**: 100% truy cập status cross-tenant trả không tìm thấy (conceal).
- **SC-010**: Migration Layer 2 upgrade, repeat-upgrade và xác minh head pass; head
  Foundation và Layer 1 vẫn được báo đúng.
- **SC-011**: Demo từ F007 publication đến F008 queued run chạy được từ clean checkout.

Không dùng latency/throughput giả định làm gate. Nếu cần mục tiêu hiệu năng: đo baseline
trong F008, chốt ngưỡng sau benchmark.

## Gold Fixtures

Fixture MUST dùng schema F007 thực tế. MUST NOT thêm `plan_fingerprint` vào event.

1. `valid-sql-ready`
2. `duplicate-redelivery`
3. `concurrent-redelivery`
4. `different-event-same-plan`
5. `same-event-different-payload`
6. `unsupported-event-version`
7. `unsupported-plan-version`
8. `tenant-mismatch`
9. `asset-id-mismatch`
10. `asset-version-mismatch`
11. `plan-version-mismatch`
12. `catalog-reference-mismatch`
13. `plan-blocked`
14. `plan-stale`
15. `plan-superseded`
16. `trust-provisional`
17. `unsupported-processor`
18. `plan-read-transient`
19. `plan-not-found`
20. `secret-canary`
21. `cross-tenant-status`
22. `crash-after-commit-before-ack`

Nên tái sử dụng gold SQL F007 (ví dụ `tbl_24`) cho `valid-sql-ready` và E2E US6 khi identity
khớp.

## In Scope / Out of Scope

### In scope

- Layer 2 package bootstrap (chỉ khu vực intake).
- Consumer contract `layer1.asset.published` `1.0`.
- ProcessingPlan `1.0` consumer/reader boundary.
- Cầu nối public event F007 → F008.
- Inbox và deduplication.
- `ProcessingRun` và state machine tối thiểu.
- `WorkflowSnapshot`.
- Lập route SQL structured (không chạy extractor).
- Migration namespace Layer 2.
- Layer 2 outbox/internal command.
- GET run status.
- Wiring API/worker/composition root.
- Unit, contract, architecture, integration, E2E, security, migration tests.
- Gold fixtures và demo command.
- Tài liệu/runbook/version-matrix/CI evidence để đóng feature.

### Out of scope

- Truy cập source database; thực thi SQL; extraction/cleaning/normalization.
- Polars, Pandera, PDF/DOCX parsing, Docling, OCR, REST/MCP data retrieval.
- LangGraph, LLM, multi-agent, entity resolution, Customer 360, embedding/graph.
- Human review UI, CuratedDataPackage, Layer 3 handoff.
- Service/repository độc lập mới; Kafka.
- Public manual run creation API trong P1.
- Refactor hoặc đổi contract F007 không cần thiết.
- Package rỗng cho feature sau; biến F008 thành extraction.

## Assumptions

- Contract runtime F007 (`ProcessingPlanView`, `asset_published_event`, JSON Schema event
  `additionalProperties: false`) là nguồn sự thật v1.0; tài liệu SRS/SDS Layer 2 nếu khác
  MUST được ghi nhận, không được vá event/plan v1.0.
- Tài liệu Google “KLTN_Data platform” (SDS Layer 2 / L2-M01) không fetch được trong phiên
  specify này; ánh xạ `L2-M01-BR01`–`BR06`, `BR08` dựa trên prompt F008 và Constitution
  VI/XI. Nếu bảng BR/AC gốc khác số, `/clarify` hoặc `/plan` đối chiếu mà không đổi contract
  F007.
- JSON Schema plan có field tùy chọn không có trên HTTP view; F008 consume view runtime.
- `GET /api/v7/processing-plans/{plan_id}` hiện gắn identity tenant của Layer 1; `/plan`
  chọn đọc HTTP với principal intake hay mapping composition-root qua public DTO.
- `producer` bắt buộc `data-platform-api` theo schema hiện tại.
- F007 P1 chỉ gold SQL TABLE/VIEW; F008 P1 cùng phạm vi route.
- Nền tảng đã có LocalBearer, correlation, UTC, error envelope, redaction, Celery/Redis,
  dual PostgreSQL, architecture checker; F008 tái sử dụng, không thêm runtime library trừ
  khi `/plan` chứng minh bắt buộc (kèm pin, lockfile, license/security).
- `CANCELLED` có trong model; API hủy công khai không P1.
- Public POST create-run không P1.
- Retry budget số học = platform default; F008 chỉ phân retryable vs không.
- `correlation_id` không phải khóa uniqueness Layer 2.

### Dependencies

- F007: ProcessingPlan `READY`, `layer1.asset.published` `1.0`, GET plan, outbox publication.
- F000: bootstrap, health, migrate multi-namespace, quality gate.
- Constitution v1.0.0 và `scripts/check_architecture.py` (`ARCH005`).
- F009 sẽ consume run `QUEUED` / outbox command; F008 không triển khai extractor.

### Risks

- SDS Layer 2 có thể mô tả field (`plan_fingerprint` trên event, `allowed_processors`, …)
  không có trên runtime v1.0 — F008 không thêm field; risk khóa luận nếu reviewer đối chiếu
  SDS chứ không đối chiếu repo.
- Đọc plan qua HTTP loopback vs in-process DTO: sai lựa chọn có thể vi phạm atomicity
  (giữ transaction khi gọi ngoài) hoặc boundary — `/plan` phải research.
- `GetProcessingPlan` hiện lấy plan mới nhất theo `plan_id`; F008 vẫn MUST so
  `processing_plan_version` với event và fail nếu khác (không im lặng dùng latest).

## Constitution Check

Đầu vào cho plan; không sửa constitution.

| Principle | Áp dụng F008 |
|-----------|----------------|
| I Modular Monolith First | Sibling `layer2` trong cùng repo; không service mới |
| II Layer/Module Boundary | `api/workers → application → domain`; infra qua port |
| III Không phụ thuộc trực tiếp | Chỉ `layer1.contracts` nếu cần; ARCH005 pass |
| IV Data ownership | Schema `layer2_processing`, migration riêng |
| V Contract first | Event/plan v1.0 strict; producer–consumer tests |
| VI Handoff năm layer | Layer 1 công bố plan+event; Layer 2 sở hữu run |
| VII Provenance/version | Snapshot bất biến; fingerprint persist; không silent overwrite plan |
| VIII Human-governed AI | Không LLM/agent trong F008 |
| IX Agent scoped | Không tool/MCP execution |
| X Secure by design | No secret, tenant conceal, forbidden-key |
| XI Idempotent/recoverable | Hai lớp idempotency, retry hữu hạn, outbox |
| XII Testable | AC → fixture → unit/contract/integration/E2E/security/migration |
| XIII Observable | Correlation xuyên biên; metrics intake |
| XIV Spec before implementation | Specify only; chưa code |
| XV Smallest complete slice | Intake QUEUED, không extraction |

## Definition of Done

F008 hoàn thành khi:

- Event F007 hợp lệ tạo đúng một run `QUEUED` với snapshot bất biến và `correlation_id` giữ
  nguyên.
- Redelivery tuần tự, đồng thời, semantic duplicate và crash-after-commit không tạo
  duplicate.
- Mọi mismatch/version/policy/secret fixture bị chặn trước source access.
- 0 extractor / source adapter.
- Status API tenant-isolated, redact, conceal cross-tenant.
- E2E F007 outbox → F008 consumer qua public event boundary.
- Architecture: 0 import nội bộ xuyên layer; không package extraction rỗng.
- Migration Layer 2 độc lập; status báo đúng cả ba namespace.
- Traceability P1: story → FR → AC → fixture/test.
- Automated tests, không thay bằng demo thủ công.

Không thuộc DoD F008: extraction, Kafka, POST create-run công khai, đổi contract F007,
package Layer 2 ngoài intake, dependency ML/OCR.

## Source References

- **SRC-01 — Prompt F008**: phạm vi, AC, fixture, error catalog, ownership, architecture
  outcome.
- **SRC-02 — Constitution v1.0.0**.
- **SRC-03 — F007 spec + contracts**:
  `specs/008-publish-catalog-handoff/spec.md`,
  `processing-plan.schema.json`, `publication-events.schema.json`.
- **SRC-04 — Runtime**: `layer1/contracts/v7/processing_plan.py`,
  `layer1/domain/publication_events.py`, `GET /api/v7/processing-plans/{plan_id}`.
- **SRC-05 — Architecture checker**: `scripts/check_architecture.py`.
- **SRC-06 — SDS Layer 2 (L2-M01, quy trình Layer 2)**: cùng Google Doc khóa luận; không đọc
  được bản live trong phiên này. Baseline = repo. Sai khác SDS vs runtime ghi ở Assumptions
  và Risks.

## Traceability

| User Story | Functional Requirement | Acceptance Criterion | Fixture / test level |
|------------|------------------------|----------------------|----------------------|
| US1 | FR-EVT-001, FR-PLAN-001/003, FR-ROUTE-001/004, FR-SNAP-001, FR-STATE-001, FR-OBS-003 | F008-AC-001 | `valid-sql-ready` — unit/integration |
| US2 | FR-IDEM-001–004, FR-ATOM-001–002, FR-RETRY-003 | F008-AC-002 | `duplicate-redelivery` — integration |
| US2 | FR-IDEM-004, FR-ATOM-001 | F008-AC-003 | `concurrent-redelivery` — integration |
| US2 | FR-IDEM-002 | F008-AC-004 | `different-event-same-plan` — integration |
| US2 | FR-IDEM-003, FR-SEC-004 | F008-AC-005 | `same-event-different-payload` — security/integration |
| US2 | FR-IDEM-001, FR-BRIDGE-004 | F008-AC-016 | `crash-after-commit-before-ack` — integration |
| US3 | FR-EVT-001/002, FR-PLAN-005 | F008-AC-006 | `unsupported-event-version`, `unsupported-plan-version` — contract |
| US3 | FR-PLAN-002, FR-ERR-001 | F008-AC-007 | mismatch fixtures 8–12 — unit/contract |
| US3 | FR-PLAN-003 | F008-AC-008 | `plan-blocked`, `plan-stale`, `plan-superseded` — unit |
| US3 | FR-PLAN-003 | F008-AC-009 | `trust-provisional` — unit |
| US3 | FR-ROUTE-003 | F008-AC-010 | `unsupported-processor` — unit |
| US3 | FR-EVT-004, FR-SEC-001 | F008-AC-014 | `secret-canary` — security |
| US4 | FR-RETRY-001/003, FR-PLAN-001 | F008-AC-011 | `plan-read-transient` — integration |
| US4 | FR-RETRY-002, FR-PLAN-004 | F008-AC-012 | `plan-not-found` — integration |
| US5 | FR-API-001/002, FR-SEC-002 | F008-AC-013 | `cross-tenant-status` — contract/E2E |
| US6 | FR-BRIDGE-001–004, FR-ARCH-002, FR-OBS-003 | F008-AC-015 | F007 gold SQL + E2E |
| US6 | FR-SNAP-001, FR-STATE-003 | F008-AC-017 | snapshot immutability — unit/integration |
| Nền | FR-OWN-001, FR-MIG-001/002, FR-ARCH-001 | SC-007, SC-010 | architecture + migration tests |
