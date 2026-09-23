# Feature Specification: F007 — Publish Metadata Catalog & Handoff to Layer 2

**Feature Branch**: `main` (nhánh hiện tại; không có hook tạo nhánh cho lần specify này)

**Feature ID**: `F007`

**Feature Directory**: `specs/008-publish-catalog-handoff`

**Created**: 2026-09-23

**Status**: Draft

**Input**: User description: "F007 Publish Metadata Catalog & Handoff (L1-M09); ưu tiên
nghiệp vụ, logic chính và sản phẩm đầu ra; giảm task môi trường, hỗ trợ, security/timeout/
harden xung quanh."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

## Feature Overview

F007 là vertical slice đầu tiên của **Module L1-M09 — Catalog Publication & ProcessingPlan
Handoff** trên **Layer 1 — Connectivity & Metadata Intelligence**. Feature nhận metadata đã
được xác minh từ F006 và **công bố** sang catalog tìm kiếm/quản trị, đồng thời tạo **hợp đồng
bàn giao ổn định** để Layer 2 biết cần xử lý asset nào và theo định hướng nào.

**Điểm nhấn xuyên suốt:** F006 quyết định metadata nào được tin cậy. F007 công bố metadata
đó một cách an toàn, idempotent và tạo hợp đồng ổn định để Layer 2 tiếp tục xử lý.

F007 MUST tái sử dụng contract đã có: tenant và authorization; canonical DataAsset và
AssetVersion; verified/rejected/provisional/stale annotation; EvidenceReference; owner,
steward, domain, glossary, sensitivity, PII; quality/profile summary khi nguồn hỗ trợ; audit;
outbox/event; optimistic concurrency; standard error; UTC timestamp; idempotency;
publish-eligibility từ F006. F007 MUST NOT xây classification, human review, discovery hay
extraction mới.

Pipeline nghiệp vụ:

1. Nhận yêu cầu publish cho một `asset_id` + `asset_version` cụ thể.
2. Kiểm tra quyền, tenant và eligibility ngay trước khi công bố.
3. Tạo desired catalog projection và publication intent.
4. Upsert catalog entity theo mapping loại asset, idempotent.
5. Khi catalog xác nhận thành công: lưu catalog reference, đánh dấu publication SUCCEEDED,
   đưa `ProcessingPlan v1` sang READY, ghi outbox.
6. Phát `catalog.publication_succeeded` rồi `layer1.asset.published`.
7. Nếu catalog hoặc broker lỗi: giữ metadata nội bộ, retry hoặc conflict/reconcile — không
   giả thành công.

F007 là **ranh giới kết thúc Layer 1**. F007 chỉ công bố metadata và tạo hợp đồng bàn giao;
F007 không thực thi extraction, cleaning hoặc enrichment của Layer 2.

### Business Outcome

Demo cốt lõi: một Data Asset đã VERIFIED trong F006 được publish lên catalog; republish cùng
phiên bản không tạo entity trùng; catalog hiển thị owner, domain, glossary, sensitivity, PII,
verification state và evidence summary; hệ thống tạo `ProcessingPlan v1`; Layer 2 nhận đúng
một sự kiện `layer1.asset.published` hợp lệ; plan và event không chứa credential; catalog lỗi
tạm thời không làm mất trạng thái VERIFIED; ETag conflict không ghi đè thay đổi bên ngoài
một cách im lặng.

### Delivery Focus

Lần specify này ưu tiên **sản phẩm đầu ra** và **logic công bố / bàn giao**:

- Eligibility gắn đúng asset version (không dùng “latest” mơ hồ).
- Desired catalog projection + mapping SQL TABLE/VIEW (P1).
- Publication lifecycle và upsert idempotent.
- ProcessingPlan v1 READY chỉ sau catalog thành công.
- Outbox: `layer1.asset.published` sau khi catalog được xác nhận.
- Không rò credential/secret/sample trong projection, plan, event, log, audit.
- ETag conflict → CONFLICT, không blind overwrite (hành vi demo bắt buộc).

Các hạng mục môi trường, support tooling, timeout/retry matrix số học, circuit breaker,
observability stack, security hardening mở rộng (secret rotation, sanitization engine,
residency, production notification) MUST được **tái sử dụng từ nền tảng** hoặc **để P2 /
ngoài slice đầu**. Chúng không blocking demo publish.

Safety nghiệp vụ **không được cắt**:

- Internal Layer 1 state là nguồn sự thật; catalog chỉ là projection.
- Eligibility kiểm tra lại ngay trước publication.
- Không phát `layer1.asset.published` trước khi catalog xác nhận thành công.
- Retry cùng desired version / idempotency key không tạo duplicate entity, READY plan hoặc
  logical event.
- Không credential trong contract bàn giao.
- ETag conflict không silent overwrite.
- Tenant isolation trên identity catalog.

Reconciliation đầy đủ, deprecation lifecycle, mapping PDF/REST/MCP và provisional
publication là **P2/P3**. Slice P1 MUST không thiết kế model khiến các luồng đó sau này phải
phá vỡ contract.

### Actors

- **Data Steward**: publish asset đã review; xem publication status và lỗi nghiệp vụ; xem
  catalog reference; yêu cầu retry khi thất bại; xử lý reconciliation khi conflict/drift (P2).
  MUST NOT publish ngoài tenant; MUST NOT ghi đè catalog khi CONFLICT; MUST NOT thực thi
  Layer 2 processing.
- **Data Engineer**: publish technical asset đủ điều kiện; theo dõi attempt; kiểm tra
  ProcessingPlan cho Layer 2. MUST NOT nhận credential từ plan/event.
- **Platform Administrator**: quản lý publication/mapping policy (P2); dead-letter và
  reconciliation khi cần (P2). MUST NOT dùng catalog làm operational database của Layer 1.
- **Layer 2 Consumer**: nhận `layer1.asset.published`; đọc ProcessingPlan được tham chiếu;
  kiểm tra `schema_version`; dùng source/raw reference để bắt đầu processing. MUST NOT phụ
  thuộc database nội bộ Layer 1; MUST NOT nhận credential từ Layer 1.
- **Monitoring/Control Plane**: quan sát success/failure publication (kế thừa nền tảng).
  MUST NOT tự thay đổi metadata nghiệp vụ.

### Boundary and Ownership

| Feature | Làm | Không làm |
|---------|-----|-----------|
| **F006** | Review, verified annotation, publish-eligibility | Catalog upsert, ProcessingPlan, `layer1.asset.published` |
| **F007** | Eligibility publish, catalog projection, upsert catalog, ProcessingPlan, outbox handoff, conflict/reconcile (P2) | Classification, HITL decision, Layer 2 execution |
| **Layer 2** | Consume event + plan; extraction/cleaning/enrichment | Quyết định verification; sở hữu publication intent |

- **L1-M09** sở hữu Publication, desired catalog projection, catalog reference/ETag,
  ProcessingPlan (tạo và READY), outgoing publication events, reconciliation report (P2).
- **L1-M08** sở hữu verified annotation và publish-eligibility; F007 consume, không quyết
  định review.
- **L1-M05** sở hữu asset identity/version.
- Catalog bên ngoài sở hữu bản chiếu tìm kiếm/quản trị, **không** sở hữu workflow state Layer 1.

## Problem Statement

Sau F005 và F006, metadata kỹ thuật, semantic, governance, evidence và quyết định review đã
tồn tại trong workflow nội bộ Layer 1 nhưng chưa tìm kiếm được trên catalog và chưa có hợp
đồng để Layer 2 bắt đầu xử lý. Nếu công bố không có eligibility, idempotency và thứ tự sự
kiện rõ ràng, hệ thống sẽ tạo entity trùng, phát success giả khi catalog lỗi, ghi đè chỉnh
sửa bên ngoài, hoặc để Layer 2 chạy khi metadata chưa được công bố.

F007 giải quyết khoảng trống đó: chỉ publish phiên bản đủ điều kiện, chiếu metadata sang
catalog một lần có hiệu lực, và bàn giao ProcessingPlan sau khi catalog được xác nhận.

## User Scenarios & Testing *(mandatory)*

Mã truy vết: `F007/US1`, `F007/FR-ELIG-001`, `F007/AC-001`.

### User Story 1 - Publish SQL asset đã VERIFIED (Priority: P1)

**ID**: US1

Là Data Steward, tôi muốn publish một SQL asset đã VERIFIED để người dùng catalog xem
technical metadata, owner, domain, glossary, sensitivity, quality summary và verification
state.

**Why this priority**: Đây là demo bắt buộc và giá trị nghiệp vụ cốt lõi của L1-M09.

**Independent Test**: Publish đúng `asset_id` + `asset_version` của gold SQL VERIFIED; kiểm
tra catalog entity, catalog reference nội bộ và ProcessingPlan READY.

**Acceptance Scenarios**:

1. **Given** SQL Table VERIFIED có owner, domain, glossary đã duyệt, sensitivity và evidence,
   **When** Steward publish đúng asset version, **Then** publication được enqueue, catalog
   Table được tạo/cập nhật đúng mapping, verification state hiển thị được, catalog reference
   được lưu, ProcessingPlan v1 READY, và `layer1.asset.published` được phát
   (`L1-M09-AC01`, `L1-M09-BR01/BR04/BR09`).
2. **Given** request không chỉ định `asset_version` hoặc dùng “latest” không xác định,
   **When** publish, **Then** bị từ chối bằng lỗi nghiệp vụ rõ ràng; không suy diễn version
   khác.

---

### User Story 2 - Publish lại không tạo duplicate (Priority: P1)

**ID**: US2

Là Data Engineer, tôi muốn retry cùng publication sau lỗi hoặc gửi lại cùng idempotency key
mà không tạo catalog entity, ProcessingPlan hoặc logical event trùng.

**Why this priority**: Exactly-once-effective là điều kiện tin cậy của catalog và Layer 2.

**Independent Test**: Gửi lại cùng asset version, desired version và idempotency key; khẳng
định một publication, một catalog identity, một READY plan.

**Acceptance Scenarios**:

1. **Given** publication đã tồn tại, **When** client gửi lại cùng idempotency key, **Then**
   không tạo publication logic mới và client nhận reference hiện tại (`L1-M09-AC02`).
2. **Given** catalog đã thành công nhưng broker tạm lỗi, **When** outbox retry, **Then**
   không tạo lại catalog entity hay READY plan; cuối cùng chỉ một `layer1.asset.published`
   có hiệu lực (`L1-M09-AC07`, `CR-09`).

---

### User Story 3 - Layer 2 nhận ProcessingPlan (Priority: P1)

**ID**: US3

Là Layer 2 Consumer, tôi muốn nhận contract ổn định mô tả asset, input reference,
sensitivity, quality gates và recommended processors để bắt đầu processing mà không đọc
database nội bộ Layer 1.

**Why this priority**: D-08 — ProcessingPlan v1 là contract duy nhất sang Layer 2.

**Independent Test**: Validate schema plan + event; quét secret; consumer deduplicate theo
event/plan identity.

**Acceptance Scenarios**:

1. **Given** publication SUCCEEDED, **When** Layer 2 đọc event, **Then** payload có
   asset/version, catalog reference, processing plan ID/version, trust state và
   `schema_version` (`L1-M09-AC06`, `D-08`).
2. **Given** source dùng password/token, **When** projection, plan và event được tạo,
   **Then** không output nào chứa credential, secret value hoặc usable credential reference
   (`CR-01`).

---

### User Story 4 - An toàn khi catalog tạm lỗi (Priority: P1)

**ID**: US4

Là Platform Administrator, tôi muốn publication được đánh dấu retry khi catalog tạm lỗi mà
không mất verified metadata và không tạo trạng thái thành công giả.

**Why this priority**: Catalog không phải nguồn sự thật; không được mất VERIFIED vì lỗi
projection.

**Independent Test**: Catalog trả lỗi tạm; nội bộ vẫn VERIFIED; không có
`layer1.asset.published`; lịch sử attempt được giữ.

**Acceptance Scenarios**:

1. **Given** asset VERIFIED hợp lệ, **When** catalog trả lỗi tạm (ví dụ không sẵn sàng),
   **Then** publication RETRYING nếu còn ngân sách retry nền tảng; annotations VERIFIED
   nguyên; chưa phát success event (`L1-M09-AC03`).
2. **Given** lỗi không retryable (mapping không hỗ trợ, payload invalid, không đủ quyền
   nghiệp vụ), **When** publication thất bại, **Then** không blind retry; FAILED với mã lỗi
   rõ; metadata nội bộ không bị xóa.

---

### User Story 5 - Conflict ETag không ghi đè im lặng (Priority: P1)

**ID**: US5

Là Data Steward, tôi muốn hệ thống phát hiện catalog entity đã bị chỉnh sửa bên ngoài để
thay đổi người dùng không bị ghi đè im lặng.

**Why this priority**: CR-05 và demo bắt buộc; silent overwrite phá governance.

**Independent Test**: External ETag khác ETag đã lưu; publish update; trạng thái CONFLICT;
không overwrite.

**Acceptance Scenarios**:

1. **Given** catalog entity đã chỉnh sửa ngoài hệ thống, **When** F007 update bằng ETag cũ,
   **Then** publication CONFLICT, không overwrite, và có báo cáo/task đối soát chỉ ra
   internal version, external version và field khác biệt (`L1-M09-AC04`).

---

### User Story 6 - Cập nhật trust state và version mới (Priority: P2)

**ID**: US6

Là Data Steward, tôi muốn asset version mới cập nhật cùng logical catalog entity khi
identity tự nhiên không đổi, và trust state STALE/REJECTED không bị trình bày như VERIFIED.

**Why this priority**: Catalog phải phản ánh niềm tin hiện hành sau F006, nhưng không chặn
demo publish lần đầu.

**Independent Test**: Version mới cùng natural identity; STALE cập nhật trust state catalog;
plan cũ SUPERSEDED/STALE.

**Acceptance Scenarios**:

1. **Given** annotation từng VERIFIED trở thành STALE, **When** publish hoặc đối soát,
   **Then** catalog không còn trình bày VERIFIED; plan cũ không được phát như plan hiện hành.
2. **Given** natural identity thực sự đổi, **When** publish, **Then** áp dụng policy
   rename/remove-add rõ ràng; không merge hai asset chỉ vì tên giống nhau.

---

### User Story 7 - Đồng bộ lifecycle deprecated (Priority: P2)

**ID**: US7

Là Data Steward, tôi muốn asset không còn xuất hiện qua đủ discovery run theo policy được
đánh dấu deprecated trên catalog thay vì xóa vĩnh viễn.

**Why this priority**: L1-M09-BR08; bảo toàn lịch sử, không cần cho happy-path demo.

**Independent Test**: Đạt missing threshold; catalog deprecated; không hard-delete.

**Acceptance Scenarios**:

1. **Given** asset missing đủ ngưỡng policy (mặc định ba discovery run), **When** lifecycle
   reconciliation chạy, **Then** catalog đánh dấu deprecated, lịch sử/publication reference
   còn, không automatic hard delete (`L1-M09-AC05`).

---

### User Story 8 - Reconcile catalog drift (Priority: P2)

**ID**: US8

Là Platform Administrator, tôi muốn chạy reconciliation để biết catalog có phản ánh desired
internal metadata hay không.

**Why this priority**: L1-M09-BR10; P1 chỉ cần CONFLICT ETag; báo cáo drift đầy đủ là P2.

**Independent Test**: So version/fingerprint/field; missing entity; không kéo external edit
vào governed fields.

**Acceptance Scenarios**:

1. **Given** desired version khác external version, **When** reconciliation chạy, **Then**
   report có internal version, external version và field diff; không tự động ghi ngược
   governed fields; không blind overwrite (`L1-M09-AC08`).

---

### User Story 9 - Provisional publication (Priority: P3)

**ID**: US9

Là Data Steward, tôi muốn publish PROVISIONAL khi policy cho phép, với trust state rõ ràng
không bị nhầm VERIFIED.

**Why this priority**: Mở rộng policy; demo P1 dùng VERIFIED.

**Independent Test**: PROVISIONAL đủ threshold, không Restricted, không conflict nghiêm;
catalog hiện PROVISIONAL.

**Acceptance Scenarios**:

1. **Given** PROVISIONAL đạt threshold, không conflict nghiêm, không Restricted, policy cho
   phép, **When** publish, **Then** catalog hiện PROVISIONAL, không trình bày VERIFIED.

---

### User Story 10 - Mapping PDF, REST, MCP (Priority: P3)

**ID**: US10

Là Data Engineer, tôi muốn các loại asset khác SQL được chiếu đúng loại catalog và
recommendation Layer 2, mà không gọi endpoint hay invoke tool.

**Why this priority**: Mở rộng mapping; P1 chốt SQL.

**Independent Test**: Fixtures C–E; publication không gọi API/MCP.

**Acceptance Scenarios**:

1. **Given** PDF/document, **When** publish, **Then** mapping container/document giữ
   location, MIME, size, checksum, version; không nhúng nội dung; plan gợi ý document
   processing.
2. **Given** REST operation, **When** publish, **Then** mapping API tương ứng hoặc extension
   đã version hóa; không gọi endpoint.
3. **Given** MCP tool có side effect `HUMAN_APPROVAL_REQUIRED`, **When** publish, **Then**
   safety policy xuất hiện trên catalog/plan; plan không yêu cầu auto-invoke.

### Edge Cases

- Asset ARCHIVED, BLOCKED, REJECTED, hoặc policy cấm publish: dừng với
  `PUBLICATION_NOT_ELIGIBLE`; không thay thế ngầm version khác.
- Glossary term chưa tồn tại hoặc chưa steward approve: không gán như governed term; từ
  chối hoặc yêu cầu review theo policy; không tự tạo term.
- Loại asset chưa mapping: `CATALOG_MAPPING_UNSUPPORTED`; không silently drop; không đoán
  identity.
- Timeout catalog sau khi có thể đã ghi thành công: reconcile/lookup identity trước khi
  retry create; không duplicate (chi tiết timeout số học: nền tảng, không phải backlog F007).
- ProcessingPlan không validate sau catalog thành công: không phát `layer1.asset.published`;
  trạng thái cần xử lý rõ (`PROCESSING_PLAN_INVALID`); retry plan không tạo thêm catalog
  entity.
- Worker/event giao lại: exactly-once-effective trên publication, catalog identity, READY
  plan và logical event.
- Hai tenant cùng display name/source name: identity tách tenant; không đọc/sửa/reconcile
  chéo.
- SUCCEEDED không chuyển ngược PUBLISHING.
- Unsupported `schema_version` phía Layer 2: consumer từ chối bằng
  `CONTRACT_VERSION_UNSUPPORTED`; Layer 1 không im lặng hạ version.

## Publication Eligibility

Publication MUST gắn `asset_id` và `asset_version` cụ thể. MUST NOT dùng “latest version”
không xác định trong request hoặc event.

Điều kiện mặc định:

| Trust / lifecycle | Publish? |
|-------------------|----------|
| `VERIFIED` | Được phép nếu không có security/lifecycle blocker |
| `PROVISIONAL` | P3: chỉ khi policy cho phép, confidence đạt threshold, không serious conflict, không Restricted |
| `STALE` | Không như VERIFIED hiện hành; nếu entity đã có, cập nhật trust state STALE |
| `REJECTED` | Không publish thành metadata hiện hành |
| `BLOCKED` / ARCHIVED / policy cấm | Không publish |
| `DEPRECATED` | Giữ entity, đánh dấu deprecated; không hard-delete |

Bắt buộc khác:

- Asset và source đúng tenant.
- Asset version tồn tại, immutable, hợp lệ.
- Canonical metadata vượt validation bắt buộc.
- Không unresolved security conflict.
- Glossary term tham chiếu tồn tại hoặc đã steward approve.
- Đủ dữ liệu để mapping catalog.
- ProcessingPlan tạo và validate được theo schema được hỗ trợ.

Eligibility MUST được kiểm tra lại ngay trước external publication. Nếu không còn đủ điều
kiện: dừng với lỗi nghiệp vụ; MUST NOT publish version khác thay thế.

## Catalog Projection and Source-Type Mapping

Trước khi publish, hệ thống MUST tạo desired catalog projection:

- Gắn tenant, asset ID, asset version, `desired_catalog_version`, mapping version.
- Deterministic identity; không dùng display name đơn lẻ làm unique key.
- Fingerprint hoặc tương đương để so sánh với external state.
- Chỉ lấy canonical asset version và annotation hợp lệ.
- Không chứa credential, secret, sample thô/masked, hay toàn bộ nội dung tài liệu.
- Giữ reference nguồn nội bộ thay vì sao chép raw data.

Nhóm metadata được chiếu (khi có):

- **Technical**: tên và qualified identity, loại asset/source, schema/fields/types/constraints;
  file MIME/size/checksum; API path/method/schema summary; MCP resource/tool identity và
  safety classification.
- **Semantic**: domain, business concept, glossary, description đã xác minh, confidence,
  method, verification state.
- **Governance**: owner, steward, sensitivity, PII, lifecycle, trust state, policy tags.
- **Quality summary**: row/record count, freshness, null-rate, uniqueness, schema/gate
  status — không sample.
- **Provenance**: source, asset/version, discovery/classification/review, evidence
  **summary + versioned reference**, ProcessingPlan — không nội dung evidence nhạy cảm.

Mapping P1:

- **SQL TABLE/VIEW** → catalog Table; fields → columns; PK/FK/constraint khi có; owner,
  domain, glossary, classification qua reference/tag phù hợp.

Mapping P3 (contract sẵn, không blocking demo SQL):

- **S3/Drive/File/PDF** → Container/custom properties; giữ location, MIME, size, checksum,
  version; không nhúng PDF; plan gợi ý document processing.
- **REST API** → API collection/endpoint nếu catalog hỗ trợ, không thì extension đã version
  hóa; không gọi endpoint lúc publish.
- **MCP RESOURCE/TOOL** → mapping entity/property/tag đã version hóa; tool side effect phải
  hiện `HUMAN_APPROVAL_REQUIRED` hoặc tương đương; F007 tuyệt đối không invoke MCP tool.
- **Unsupported**: lỗi mapping rõ hoặc chuyển đối soát thủ công; không đoán identity.

## Publication State Machine

Trạng thái publication:

`PENDING` → `PUBLISHING` → `SUCCEEDED` | `RETRYING` | `FAILED` | `CONFLICT` |
`RECONCILIATION_REQUIRED`

Quy tắc:

- Request hợp lệ → PENDING (enqueue, không chờ xong catalog trong request).
- Bắt đầu thao tác catalog → PUBLISHING.
- Catalog xác nhận thành công → SUCCEEDED; lưu external ID/version/ETag; READY plan; ghi
  outbox.
- Lỗi tạm, còn retry budget nền tảng → RETRYING; hết budget → FAILED (dead-letter theo
  nền tảng).
- ETag conflict → CONFLICT.
- Kết quả catalog không xác định hoặc mismatch → RECONCILIATION_REQUIRED.
- SUCCEEDED MUST NOT về PUBLISHING.
- Retry tạo attempt mới hoặc retry có lịch sử; MUST NOT xóa attempt trước.
- Mọi transition MUST được audit.

Catalog trust state đọc được trên entity (tag hoặc thuộc tính tương đương): `PROVISIONAL`,
`VERIFIED`, `STALE`, `REJECTED`, `DEPRECATED`.

## Idempotency and Versioning

- Cùng `asset_id`, `asset_version`, `desired_catalog_version` và idempotency key MUST không
  tạo publication logic mới.
- Cùng desired version MUST không tạo catalog entity trùng.
- Retry sau lỗi broker MUST NOT gọi lại catalog create nếu catalog đã thành công.
- Asset version mới cập nhật cùng logical entity khi natural identity không đổi.
- Đổi natural identity: policy rename/remove-add; không merge vì trùng tên.
- Publication request MUST có correlation ID và idempotency key.
- Duplicate worker/event delivery MUST exactly-once-effective: hạ tầng có thể giao lại;
  kết quả nghiệp vụ không duplicate entity, READY plan, hay processing outcome.

ProcessingPlan immutable theo version. Asset version mới → plan version mới. Đổi trust
state, policy hoặc quality gate ảnh hưởng execution → version/superseding plan. Chỉ một
plan READY hiện hành cho cùng asset version và publication version. Plan cũ giữ audit.
Plan STALE/SUPERSEDED MUST NOT phát như hiện hành.

## ProcessingPlan v1 Contract

`ProcessingPlan v1` là **contract duy nhất** từ Layer 1 sang Layer 2 (`D-08`). Plan khai
báo input và yêu cầu processing; MUST NOT chạy extractor, parser hay enrichment.

Trường identity bắt buộc: `processing_plan_id`, `processing_plan_version`, `schema_version`,
`tenant_id`, `asset_id`, `asset_version`, `asset_type`, `trust_state`, `catalog_ref`,
`created_at`, `correlation_id`, fingerprint/idempotency identity.

Source/input: `source_id`, `source_type`, `raw_reference` hoặc `source_reference`; content
type/format/schema khi có. MUST NOT chứa username, password, bearer/refresh token, private
key, API key, credential dùng trực tiếp, hay toàn bộ raw/document content. Layer 2 dùng
reference và cơ chế truy cập được quản trị.

Governance: sensitivity, PII summary, restriction/handling policy, trust state, owner/domain
khi cần.

Quality: gates, freshness, schema checks, null/uniqueness khi có, điều kiện dừng hoặc
review nếu không đạt.

Recommended processors là **logical capability**, không buộc class triển khai:

- SQL TABLE/VIEW: structured extraction.
- PDF/DOCUMENT: document extraction / OCR khi cần / parsing (P3).
- REST: API retrieval/extraction (P3).
- MCP resource: resource retrieval (P3).
- MCP tool side effect: không auto-invoke; giữ human approval.

Lifecycle ý nghĩa (tên cụ thể thống nhất domain model hiện có): `DRAFT`, `READY`,
`SUPERSEDED`, `BLOCKED`, `STALE`. READY chỉ khi publication catalog đã SUCCEEDED và plan
validate.

## Event Behavior

Thứ tự bắt buộc sau catalog xác nhận: lưu reference → publication SUCCEEDED → plan READY →
outbox → `catalog.publication_succeeded` → `layer1.asset.published`. Nếu broker lỗi: retry
từ outbox, không tạo lại catalog/plan.

MUST NOT phát `layer1.asset.published` khi catalog chưa xác nhận; publication PENDING /
RETRYING / FAILED / CONFLICT; plan invalid hoặc không READY; asset đã STALE/BLOCKED trước
khi hoàn tất; payload không qua schema validation.

Outbox trạng thái (kế thừa nền tảng): `PENDING`, `CLAIMED`, `SENT`, `FAILED`, `DEAD_LETTER`.

`catalog.publication_succeeded` tối thiểu: publication_id, asset_id, asset_version,
external_id, catalog_ref, desired_version, external_version, result, occurred_at,
correlation_id, tenant_id.

`catalog.publication_failed` tối thiểu: publication_id, asset_id, asset_version,
desired_version, error_code, retryable, attempt, occurred_at, correlation_id, tenant_id.
Không secret, không unredacted upstream.

`layer1.asset.published` tối thiểu: event_id, event_type, schema_version `1.0`, occurred_at,
correlation_id, producer, tenant_id, asset_id, asset_version, trust_state, catalog_ref,
processing_plan_id, processing_plan_version. Consumer deduplicate theo event identity và
asset/plan identity. Event chỉ summary/reference.

## Reconciliation Behavior *(P2 trừ CONFLICT ETag thuộc P1)*

So sánh desired internal version/fingerprint với external version/fingerprint, ETag, field
governed, lifecycle/trust, sự tồn tại entity.

Kết quả: `IN_SYNC`, `INTERNAL_NEWER`, `EXTERNAL_MISSING`, `DRIFT_DETECTED`, `ETAG_CONFLICT`,
`EXTERNAL_UNREACHABLE`, `MAPPING_INCOMPATIBLE`.

- External edit MUST NOT tự đổi verified internal annotation.
- Chỉ field cấu hình rõ là bidirectional mới xét đồng bộ ngược; **mặc định không có field
  bidirectional** (governed glossary, sensitivity, PII, review decision do Layer 1 sở hữu).
- Không blind overwrite khi ETag đổi.
- Entity mất MAY recreate nếu policy cho phép.
- Deprecated cập nhật lifecycle, không hard-delete.
- Report: internal/external version, field diff, recommendation, timestamp; không secret.
- Mọi resolution thủ công MUST audit.

## Security and Tenant Isolation *(tối thiểu nghiệp vụ; harden chương trình để P2)*

Slice đầu MUST giữ các bất biến an toàn nghiệp vụ, không mở chương trình harden mới:

- Mọi publication trong tenant scope.
- Stable catalog identity ngăn hai tenant trùng tên ghi đè nhau.
- Không lưu/publish credential plaintext trong publication, plan, catalog description, log,
  event, audit.
- Không publish record sample hoặc document content nhạy cảm.
- Sensitivity/PII thể hiện bằng classification đã governed.
- Caller cần scope `catalog:publish` (hoặc tương đương nền tảng).
- Publication request/attempt/result/retry/conflict/resolution MUST audit: actor, action,
  target, tenant, asset version, desired version, result, timestamp, correlation ID; không
  secret.

Credential catalog và secret provider, sanitization engine, timeout số học: **kế thừa nền
tảng / deferred**.

## Error Behavior

Phân biệt tối thiểu:

| Mã | Ý nghĩa |
|----|---------|
| `PUBLICATION_NOT_ELIGIBLE` | Không đủ điều kiện publish |
| `PUBLICATION_VERSION_CONFLICT` | Version kỳ vọng không khớp |
| `ASSET_VERSION_NOT_FOUND` | Không có version yêu cầu |
| `ASSET_STALE` | Annotation/metadata đã STALE |
| `ASSET_BLOCKED` | Bị chặn lifecycle/policy |
| `TENANT_SCOPE_VIOLATION` | Sai tenant |
| `CATALOG_MAPPING_UNSUPPORTED` | Không mapping được loại asset |
| `CATALOG_PAYLOAD_INVALID` | Projection không hợp lệ |
| `CATALOG_AUTH_ERROR` / `CATALOG_PERMISSION_ERROR` | Không retry mù |
| `CATALOG_RATE_LIMITED` / `CATALOG_UNAVAILABLE` | Retryable theo nền tảng |
| `CATALOG_ETAG_CONFLICT` | CONFLICT, không overwrite |
| `CATALOG_WRITE_AMBIGUOUS` | Timeout/không rõ đã ghi hay chưa → reconcile trước retry |
| `OUTBOX_DELIVERY_FAILED` | Broker lỗi; retry outbox |
| `PROCESSING_PLAN_INVALID` / `PROCESSING_PLAN_NOT_READY` | Không phát published event |
| `CONTRACT_VERSION_UNSUPPORTED` | schema_version không hỗ trợ |
| `RECONCILIATION_DRIFT_DETECTED` | P2 |

Retry: lỗi tạm (mạng, quá tải, không sẵn sàng) theo **policy nền tảng sẵn có**; auth,
permission, mapping, payload, unsupported contract MUST NOT blind retry. Hết budget →
FAILED/DEAD_LETTER theo nền tảng. Chi tiết trả client/log/event/audit MUST redacted. F007
MUST NOT tạo ma trận timeout/retry riêng.

## API Behavior

`POST /v1/assets/{asset_id}:publish`

- Caller có scope publish.
- Request bắt buộc `asset_version`; hỗ trợ Idempotency-Key; có thể nhận expected
  asset/catalog version để tránh race.
- Trả `202` kèm PublicationRef khi enqueue; MUST NOT chờ xong catalog trong request.
- Không đủ điều kiện → domain error rõ.
- Cùng idempotency key → trả publication hiện có.

Hành vi đọc status (endpoint cụ thể không khóa ở specify): publication ID, asset/version,
state, attempt count, desired version, catalog reference nếu thành công, ProcessingPlan
nếu READY, error đã redacted, reconciliation state nếu conflict.

Retry thủ công chỉ khi FAILED/RETRYING theo policy, lỗi retryable hoặc actor có quyền,
asset vẫn eligible, chưa có publication SUCCEEDED khác cho cùng desired version. Retry
MUST NOT xóa lịch sử attempt.

## Requirements *(mandatory)*

### Functional Requirements

#### Eligibility

- **FR-ELIG-001**: Hệ thống MUST chỉ nhận publication cho `asset_id` và `asset_version` cụ
  thể; MUST NOT suy diễn “latest”.
- **FR-ELIG-002**: Hệ thống MUST từ chối publication khi asset sai tenant, không tồn tại,
  không immutable hợp lệ, ARCHIVED/BLOCKED, policy cấm, canonical không valid, unresolved
  security conflict, glossary chưa duyệt, thiếu mapping, hoặc không tạo được ProcessingPlan
  hợp lệ.
- **FR-ELIG-003**: `VERIFIED` MUST được phép publish khi không có blocker; `REJECTED` và
  `BLOCKED` MUST NOT publish như metadata hiện hành tin cậy.
- **FR-ELIG-004**: Eligibility MUST được đánh giá lại ngay trước thao tác catalog.
- **FR-ELIG-005**: Không đủ điều kiện MUST dừng với mã lỗi rõ và MUST NOT thay thế version
  khác.

#### Projection and mapping

- **FR-PROJ-001**: Trước catalog write, hệ thống MUST tạo desired projection gắn tenant,
  asset, version, desired catalog version, mapping version, deterministic identity và
  fingerprint.
- **FR-PROJ-002**: Projection MUST NOT chứa credential, secret, sample thô/masked, hay toàn
  bộ nội dung tài liệu/evidence.
- **FR-MAP-001**: SQL TABLE/VIEW MUST map sang catalog Table và columns, kèm owner, domain,
  glossary, classification, quality summary khi có, và trust/verification state.
- **FR-MAP-002**: Identity catalog MUST dựa trên stable/fully qualified key có tenant/source
  scope; MUST NOT dùng display name đơn lẻ.
- **FR-MAP-003**: Loại chưa hỗ trợ MUST trả `CATALOG_MAPPING_UNSUPPORTED` hoặc chuyển đối
  soát; MUST NOT silently drop hay đoán identity. (P3 cho PDF/REST/MCP mapping đầy đủ.)

#### Publication lifecycle

- **FR-PUB-001**: Request hợp lệ MUST enqueue publication PENDING và trả reference mà không
  chờ catalog xong.
- **FR-PUB-002**: Catalog xác nhận thành công mới MUST chuyển SUCCEEDED và lưu external
  reference, version, ETag.
- **FR-PUB-003**: Lỗi tạm MUST RETRYING khi còn budget nền tảng; lỗi không retryable MUST
  FAILED; ETag conflict MUST CONFLICT không overwrite.
- **FR-PUB-004**: SUCCEEDED MUST NOT chuyển về PUBLISHING; mọi transition MUST audit; retry
  MUST giữ lịch sử attempt.
- **FR-PUB-005**: Người dùng MUST xem được status: state, attempts, desired version, catalog
  ref, plan ref, lỗi đã redacted, conflict nếu có.

#### Idempotency

- **FR-IDEM-001**: Cùng idempotency key + asset version + desired version MUST trả
  publication hiện có, không tạo logic mới.
- **FR-IDEM-002**: Retry MUST exactly-once-effective đối với catalog entity, READY plan và
  logical published event.

#### ProcessingPlan

- **FR-PLAN-001**: Hệ thống MUST tạo `ProcessingPlan v1` liên kết đúng asset ID/version và
  chỉ đánh READY sau publication SUCCEEDED.
- **FR-PLAN-002**: Plan MUST chứa identity, source reference, governance, quality gates,
  recommended processor type, evidence/catalog references; MUST NOT chứa credential hay raw
  data.
- **FR-PLAN-003**: Chỉ một READY plan hiệu lực cho cùng asset version và publication
  version; plan cũ SUPERSEDED/STALE được giữ audit.
- **FR-PLAN-004**: Plan không validate MUST chặn `layer1.asset.published` với
  `PROCESSING_PLAN_INVALID`; retry plan MUST NOT tạo thêm catalog entity.

#### Events and outbox

- **FR-EVT-001**: `layer1.asset.published` MUST chỉ phát sau catalog xác nhận và plan READY
  hợp lệ (`CR-09`).
- **FR-EVT-002**: Intent publication và outgoing event MUST bền vững; lỗi broker retry
  outbox, không recreate catalog/plan.
- **FR-EVT-003**: Event published MUST mang asset/version, trust state, catalog_ref, plan
  id/version, schema_version, correlation; consumer deduplicate được.
- **FR-EVT-004**: Success/failure catalog events MUST đủ identity và error_code đã redacted;
  MUST NOT chứa secret.

#### Conflict and reconciliation

- **FR-CONFLICT-001**: ETag không khớp MUST CONFLICT, tạo báo cáo khác biệt version/field,
  MUST NOT blind overwrite (`CR-05`).
- **FR-RECON-001**: (P2) Reconciliation MUST phân biệt IN_SYNC, INTERNAL_NEWER,
  EXTERNAL_MISSING, DRIFT, ETAG_CONFLICT, UNREACHABLE, MAPPING_INCOMPATIBLE.
- **FR-RECON-002**: (P2) External edit MUST NOT ghi vào governed internal fields trừ field
  bidirectional đã cấu hình; mặc định không bidirectional.
- **FR-LIFE-001**: (P2) Asset đạt missing threshold MUST deprecated trên catalog, không
  hard-delete.

#### Tenant and secrets

- **FR-SEC-001**: Publication, đọc status, retry và reconcile MUST trong tenant; hai tenant
  cùng tên source/asset MUST ra identity tách biệt.
- **FR-SEC-002**: 0 credential/secret/usable secret reference trong projection, plan, event,
  log, audit; 0 sample làm catalog description (`CR-01`).

#### Errors

- **FR-ERR-001**: Hệ thống MUST phân biệt các mã lỗi mục Error Behavior; client nhận domain
  error rõ khi không eligible.
- **FR-ERR-002**: Auth/permission/mapping/payload/unsupported contract MUST NOT blind retry;
  retry tạm theo nền tảng.

### Key Entities

- **Publication**: ý định công bố một asset version; state machine; attempts; correlation;
  idempotency key; desired catalog version.
- **DesiredCatalogProjection**: bản chiếu cần tồn tại trên catalog; fingerprint; mapping
  version; không chứa secret/sample.
- **CatalogReference**: external id, version, ETag sau SUCCEEDED.
- **ProcessingPlan**: hợp đồng khai báo cho Layer 2; versioned; READY/STALE/SUPERSEDED.
- **PublicationAttempt**: lịch sử mỗi lần gọi catalog; kết quả; error_code; retryable.
- **OutboxEvent**: `catalog.publication_succeeded|failed`, `layer1.asset.published`.
- **ReconciliationReport** (P2): so internal/external; field diff; recommendation.
- **PublishEligibility** (F006): tín hiệu đầu vào; F007 vẫn tự re-check eligibility.

## Success Criteria *(mandatory)*

### Measurable Outcomes — P1 gate

- **SC-001**: 100% gold SQL eligible (fixtures A, B) publish đúng mapping Table/columns/
  owner/domain/glossary/tags/trust.
- **SC-002**: 0 asset BLOCKED, REJECTED hoặc không eligible được publish như trusted
  metadata.
- **SC-003**: 0 duplicate catalog entity khi retry cùng desired version; 0 duplicate READY
  plan cho cùng publication hiệu lực.
- **SC-004**: 0 `layer1.asset.published` trước khi catalog xác nhận thành công.
- **SC-005**: 100% ProcessingPlan v1 của slice P1 vượt schema validation; Layer 1–Layer 2
  contract tests pass.
- **SC-006**: 0 credential/secret trong catalog payload, plan, event, log, audit; 0
  raw/masked sample làm description.
- **SC-007**: 100% semantic claim VERIFIED được publish kèm method, confidence và evidence
  hoặc human decision (summary/reference).
- **SC-008**: ETag conflict: 0 silent overwrite; publication CONFLICT.
- **SC-009**: Catalog tạm lỗi: 0 mất internal VERIFIED; 0 success event giả.
- **SC-010**: Event broker lỗi sau catalog thành công: event không mất; đúng một published
  event hiệu lực.
- **SC-011**: Tenant isolation tests pass trên cùng display name.
- **SC-012**: Steward hoàn thành happy path demo: enqueue publish → catalog entity đúng →
  plan READY → Layer 2 thấy event, trên fixture A.

P2 / không gate slice đầu:

- Reconciliation phát hiện missing, version mismatch, field drift.
- Deprecated sau missing threshold, không hard-delete.
- Mapping PDF/REST/MCP và provisional publication.
- p95 enqueue dưới 500 ms (không gồm thời gian catalog) — số liệu khóa luận, **không** gate
  P1; latency catalog đo riêng khi nền tảng sẵn.

## Gold Fixtures

- **Fixture A — PostgreSQL Payroll Table (P1)**: FQN `ERP_DB.public.tbl_24`; domain
  HR/Payroll; Confidential; VERIFIED; owner, glossary, columns, evidence. Kỳ vọng: catalog
  Table + ProcessingPlan structured extraction.
- **Fixture B — CRM Customers (P1)**: email/phone PII; quality summary null/uniqueness. Kỳ
  vọng: PII/sensitivity tags và quality gates; không sample khách hàng.
- **Fixture F — ETag Conflict (P1)**: entity catalog bị sửa ngoài. Kỳ vọng: CONFLICT +
  report version/field.
- **Fixture G — Temporary Outage (P1)**: catalog không sẵn sàng. Kỳ vọng: RETRYING; không
  mất VERIFIED; không success event giả.
- **Fixture C — PDF Return Policy (P3)**: DOCUMENT/PDF; MIME, checksum, version, semantic
  verified. Kỳ vọng: document/container mapping + document-processing recommendation.
- **Fixture D — REST `POST /returns` (P3)**: schema summary, sensitivity; không gọi
  endpoint.
- **Fixture E — MCP `create_return` (P3)**: side effect, `HUMAN_APPROVAL_REQUIRED`; không
  auto-invoke.

## In Scope / Out of Scope

### In scope (slice đầu — sản phẩm)

- Eligibility + re-check trước catalog write.
- Desired projection và mapping SQL TABLE/VIEW.
- Publication enqueue, state machine, idempotent upsert, catalog reference/ETag.
- ProcessingPlan v1 READY sau SUCCEEDED; `layer1.asset.published` qua outbox.
- Không credential/sample trong output.
- ETag CONFLICT không overwrite.
- Catalog tạm lỗi không mất VERIFIED, không success giả.
- Gold A, B, F, G.
- Traceability L1-M09 BR01–BR04, BR07, BR09 (P1) và AC01–AC04, AC06–AC07.
- Reuse tenant/auth, error, audit, idempotency, UTC, outbox từ nền tảng.

### Explicitly deferred (không blocking F007 P1)

- Environment bootstrap, CI matrix mới, runbook production, support tooling.
- Timeout/retry/circuit-breaker matrix mới; dùng policy nền tảng.
- Security hardening ngoài tenant isolation, no-secret, publish scope, audit tối thiểu.
- Observability program (dashboard, SLO, dependency health UI).
- Reconciliation engine đầy đủ, deprecation lifecycle, bidirectional fields.
- Mapping PDF/REST/MCP đầy đủ; provisional publication.
- Catalog UI riêng; dead-letter ops console.

### Out of scope

- Source registration, connection testing, Airbyte discovery/sync.
- PDF parsing, OCR, chunking; REST data extraction; MCP tool invocation.
- Semantic classification mới; HITL UI hoặc decision mới.
- Tự tạo glossary term chưa duyệt.
- Thực thi ProcessingPlan; extraction/cleaning/entity resolution/enrichment Layer 2; full
  data movement; truyền credential cho Layer 2.
- Catalog UI thay OpenMetadata; đồng bộ hai chiều mọi field; automatic hard delete; kéo
  external edit đè governed internal metadata.
- Module Layer 3–5.
- Tên class, bảng, folder, SDK, client catalog cụ thể, worker/deployment topology
  (`plan`/`tasks`).

## Assumptions

- F006 đã tạo verified/rejected annotation và publish-eligibility; F007 vẫn tự re-check.
- Canonical asset/version, owner, domain, glossary ID, evidence reference, quality summary
  (khi có) đã có từ các feature trước.
- Catalog bên ngoài sẵn cho demo (cùng cách các feature trước giả định phụ thuộc nền tảng);
  F007 không sở hữu vận hành catalog.
- Event/outbox, optimistic concurrency, error envelope, UTC ISO-8601, correlation,
  idempotency từ nền tảng đủ dùng (`CR-02`, `CR-09`, `CR-10`).
- Không field bidirectional trừ khi policy sau này cấu hình rõ.
- Missing threshold deprecated mặc định: ba discovery run (P2).
- PROVISIONAL: policy mặc định **tắt** trên slice P1; bật là P3.
- Retry budget/timeout số học = platform default; F007 chỉ phân retryable vs không.
- NFR security/reliability/performance/observability chương trình được **kế thừa**, không
  biến thành backlog harden riêng của F007.
- Layer 2 chỉ consume contract; F007 không triển khai processing Layer 2.

### Dependencies

Publish-eligibility và verified annotation (F006); asset/version; taxonomy
domain/glossary/sensitivity; evidence references; quality summary khi có; authorization
`catalog:publish`; catalog projection destination; audit; transactional outbox.

## Traceability

| L1-M09 | Ý nghĩa | Bao phủ F007 |
|--------|---------|--------------|
| BR01 | Catalog entity mapping | FR-MAP-*, US1, AC SQL, Fixture A/B |
| BR02 | Idempotent upsert và ETag | FR-IDEM-*, FR-CONFLICT-001, US2, US5 |
| BR03 | Governed glossary và tags | FR-ELIG-002, FR-MAP-001, glossary edge |
| BR04 | Verification/trust state | FR-ELIG-003, US1, US6 |
| BR05 | Quality/profile summary | FR-MAP-001, Fixture B |
| BR06 | Lineage, provenance, evidence | FR-PROJ-*, FR-PLAN-002 |
| BR07 | Transactional outbox | FR-EVT-*, US2, US4 |
| BR08 | Tombstone/deprecation | FR-LIFE-001, US7, P2 |
| BR09 | ProcessingPlan v1 | FR-PLAN-*, US3 |
| BR10 | Reconciliation | FR-RECON-*, US8, P2; ETag P1 |
| AC01 | Verified SQL đúng mapping | US1, Fixture A |
| AC02 | Retry không duplicate | US2 |
| AC03 | Catalog lỗi không mất internal | US4, Fixture G |
| AC04 | ETag không silent overwrite | US5, Fixture F |
| AC05 | Missing → deprecated | US7, P2 |
| AC06 | Plan hợp lệ, không credential | US3, FR-SEC-002 |
| AC07 | Broker lỗi, một event hiệu lực | US2 scenario 2 |
| AC08 | Reconcile version/field diff | US8, P2 |

Cross-cutting: CR-01 → FR-SEC-002; CR-02 → correlation/idempotency/error_code; CR-03 →
asset version identity; CR-04 → claim có confidence/method/evidence/verification khi
publish VERIFIED; CR-05 → FR-CONFLICT-001; CR-09 → FR-EVT-001–002; CR-10 → UTC; D-08 →
FR-PLAN-001.

## Definition of Done

F007 slice đầu hoàn thành khi:

- Steward publish được SQL VERIFIED theo đúng version; catalog Table/columns/governance/
  trust đúng mapping.
- Cùng idempotency key không tạo publication/entity/READY plan/event trùng.
- ProcessingPlan v1 READY chỉ sau catalog SUCCEEDED; Layer 2 đọc được
  `layer1.asset.published`.
- 0 credential/sample trong output.
- Catalog tạm lỗi: RETRYING, VERIFIED còn, không success event.
- ETag conflict: CONFLICT, không overwrite, có diff version/field.
- Catalog thành công + broker lỗi: outbox retry, một event hiệu lực.
- Unit tests eligibility, state transition, idempotency, plan validation xanh.
- Contract tests plan + published event xanh.
- Integration gold A, B, F, G xanh.
- Tenant isolation và audit tối thiểu xanh (reuse platform).
- Requirement → acceptance → test traceability cho P1.

Không đưa vào DoD slice đầu: environment/support, timeout/security/observability hardening
programs, reconciliation engine đầy đủ, deprecation lifecycle, mapping PDF/REST/MCP,
provisional publication, Layer 2 execution, chọn SDK/catalog client.

## Constitution Check

- F007 ở Layer 1, module M09; không tách service mới.
- Producer: Publication, CatalogProjection, ProcessingPlan, `layer1.asset.published`.
  Consumer: Layer 2 qua public contract có version. Catalog ngoài là projection, không
  operational DB.
- Không ghi implementation stack vào spec.
- Provenance, version, no silent overwrite tuân Constitution VII.
- Human-governed: chỉ metadata F006 đã tin cậy mới publish như VERIFIED; F007 không tự
  verify.
- Agent/worker không invoke MCP tool, không gọi REST endpoint nguồn, không thực thi Layer 2.
- Tenant/RBAC/audit kế thừa platform; safety nghiệp vụ (eligibility, idempotency, outbox
  order, no secret, ETag) là P1; harden program là deferred.
