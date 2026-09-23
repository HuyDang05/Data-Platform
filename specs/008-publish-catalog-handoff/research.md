# Research — F007 Publish Metadata Catalog & Handoff

Mọi mục Technical Context đã khóa. Không còn `NEEDS CLARIFICATION`.

Thư mục spec là `008-publish-catalog-handoff`; **Feature ID vẫn F007** (L1-M09). F006 HITL
nằm ở `specs/007-hitl-review-enrichment` và là input đóng.

## 1. HTTP surface: `/api/v7` bên cạnh v6 đóng

**Decision**: Publication HTTP dùng schema `7.0` tại `/api/v7`. Spec mô tả
`POST /v1/assets/{asset_id}:publish` được **ánh xạ** thành
`POST /api/v7/assets/{asset_id}:publish`. `/api/v1`–`/api/v6` và task v1/v2/v3 không đổi.

**Rationale**: v6 đã khóa HITL. Pattern F005→F006 (v5 đóng → v6). Nhét publish vào v6
phá freeze F006. Versioned `/api/vN` là convention repo; không mở lại `/api/v1/assets`.

**Alternatives considered**: Thêm `:publish` vào `/api/v1` (phá freeze registry). Mở rộng
v6 review API (lẫn HITL với catalog). Chỉ event-driven không HTTP (không demo steward
được).

## 2. Publication aggregate + worker riêng, không OperationType mới

**Decision**: Workflow thuộc **Publication** (PENDING → PUBLISHING → terminal). HTTP chỉ
validate eligibility, tạo intent, enqueue, trả `202 PublicationRef`. Worker Celery
`catalog_publish` nhận **reference-only** `publication_id`. Không thêm `OperationType`,
không `Layer1OperationTaskV4`, không dùng engine cancel/timeout của discovery.

Outbox publication ghi cùng transaction khi catalog SUCCEEDED + plan READY.

**Rationale**: Constitution XI: catalog write là việc dài / phụ thuộc ngoài → ngoài HTTP.
OperationRun đang bind discovery/index/classify và max-attempts cứng. Publication có
CONFLICT / RECONCILIATION_REQUIRED không map sạch sang SUCCEEDED/FAILED của OperationRun.
F006 đã chứng minh aggregate riêng + outbox là đủ.

**Alternatives considered**: `OperationType.CATALOG_PUBLISH` + task v4 (đụng freeze
timeout/cancel shared, phá tuyên bố F006 “không task v4”). Sync HTTP gọi catalog (cấm XI).

## 3. Catalog adapter: HTTPX + Fake; không OpenMetadata SDK

**Decision**: Port `ExternalCatalog`. P1 default `catalog.fake.v1` (in-memory/DB-backed
fake với ETag, FQN, 503 inject, conflict inject) cho unit/integration/e2e/demo. Optional
`catalog.openmetadata-rest.v1` dùng **HTTPX đã pin**, REST entity/tag — **không** thêm
`openmetadata-ingestion` hay client SDK. Compose **không** thêm service OpenMetadata trong
slice P1 (environment deferred). Fake đủ chứng minh mapping/idempotency/ETag/outbox.

**Rationale**: Constitution XV: không thêm platform vì “có SDK”. Spec cấm chọn SDK cụ thể
trong spec; plan khóa HTTPX adapter. Demo tốc độ không chờ OM stack.

**Alternatives considered**: Pin OpenMetadata official SDK (dependency lớn, domain leak).
Gọi OM live bắt buộc (chặn demo, môi trường).

## 4. Mapping SQL P1 qua policy file; identity không dùng display name

**Decision**: `catalog-mapping-f007-v1.json`: TABLE/VIEW → catalog Table; columns từ
canonical fields; tags owner/domain/glossary/sensitivity/PII/trust. Stable FQN:
`{tenant_id}.{source_id}.{schema_name}.{object_name}` (source_id UUID, không display
name). Fingerprint: SHA-256 over RFC 8785 projection (`sha256-jcs-f007-v1`), tái sử dụng
canonical JSON F003.

PDF/REST/MCP mapping keys **có mặt** trong file với `supported: false` →
`CATALOG_MAPPING_UNSUPPORTED` (P3 bật sau không đổi HTTP 7.0).

**Rationale**: Spec: không display-name identity; không silently drop. File policy giống
glossary/review-policy.

**Alternatives considered**: Hard-code mapper trong domain (khó version). Dùng tên bảng
làm unique global (vỡ tenant isolation).

## 5. Eligibility: re-check F006 + domain publish rules

**Decision**: Consume `publish_eligibility` và `VerifiedAnnotation` **read-only**. Trước
enqueue **và** trước catalog write, domain `PublicationEligibility` re-check: tenant,
asset version tồn tại/immutable, không BLOCKED/ARCHIVED, trust VERIFIED (P1), glossary
approved, không unresolved security conflict, mapping supported, plan schema có thể tạo.
PROVISIONAL policy default **off**. Không dùng “latest”.

**Rationale**: Spec: eligibility có thể stale sau enqueue. F006 eligibility là tín hiệu,
không thay thế re-check.

**Alternatives considered**: Tin eligibility row không re-check (sai AC stale). Publish
PROVISIONAL mặc định (ngoài P1).

## 6. ProcessingPlan nội bộ Layer 1, contract 1.0 cho Layer 2

**Decision**: Bảng `processing_plans` trong `layer1_catalog`. Schema `ProcessingPlanV1`
`schema_version: "1.0"`. READY chỉ sau catalog SUCCEEDED. Layer 2 **không implement**;
contract tests đóng vai consumer (validate + reject unsupported version + secret scan).
Recommended processor P1: `STRUCTURED_EXTRACTION`. Source reference: `source_id` +
`raw_reference` (không secret).

**Rationale**: D-08. Constitution III: không import Layer 2 internals. Plan sẵn sàng khi
Layer 2 xuất hiện.

**Alternatives considered**: Event chứa full projection (payload lớn, secret risk). Layer
2 đọc SQL Layer 1 (cấm ownership).

## 7. Outbox publication, publisher in-process P1

**Decision**: Bảng `publication_outbox_events` (không FK sang `review_outbox_events`).
Events: `catalog.publication_succeeded`, `catalog.publication_failed`,
`layer1.asset.published`. States: PENDING → CLAIMED → SENT | FAILED | DEAD_LETTER.
P1 dispatcher: sau commit, in-process mark SENT **hoặc** worker outbox poll cùng process
test — **không** Kafka. Replay broker fail: retry outbox, không gọi catalog create lại
nếu publication đã SUCCEEDED.

**Rationale**: CR-09. Review outbox gắn `review_task_id`; publication cần identity riêng.

**Alternatives considered**: Tái sử dụng review_outbox (FK sai). Chỉ log (mất event).

## 8. ETag conflict và ambiguous write

**Decision**: Adapter update gửi ETag đã lưu. Mismatch → `CATALOG_ETAG_CONFLICT` →
publication CONFLICT + `ReconciliationReport` tối thiểu (internal/external version,
field names diff) — **không** overwrite. Timeout/unknown: `CATALOG_WRITE_AMBIGUOUS` →
GET-by-FQN trước retry create. Shared HTTPX timeout nền tảng; **không** ma trận timeout
mới.

**Rationale**: AC ETag + ambiguous timeout. Harden timeout program deferred.

**Alternatives considered**: Last-write-wins (cấm CR-05). Create luôn khi timeout
(duplicate).

## 9. Auth: seed publisher, không IAM mới

**Decision**: LocalBearer + `X-Tenant-ID` / `X-Environment-ID` / `X-Actor-ID`. File
`publishers-f007-v1.json` (hoặc mở rộng reviewer seed) gắn `catalog:publish` cho
`steward-hr`, `steward-crm`, `platform-admin`. Actor không có scope → ACCESS_DENIED.
GET cross-tenant → NOT_FOUND concealment. Không Keycloak.

**Rationale**: Giống F006 directory. Harden IdP deferred.

**Alternatives considered**: Mọi local-developer được publish (không test isolation).
OIDC (ngoài slice).

## 10. Libraries và môi trường

**Decision**: 0 runtime library mới. HTTPX, jsonschema, canonicaljson, Celery, SQLAlchemy
đã có. detect-secrets cho plan/event/projection. Không thêm OM image/compose, không CI
matrix mới, không SLA/metrics program.

**Rationale**: Spec delivery focus + Constitution XV.

**Alternatives considered**: openmetadata docker-compose (môi trường, chậm). Retry library
mới (thừa).
