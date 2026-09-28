# Research — F008 Layer 2 Intake Bootstrap

Mọi mục Technical Context đã khóa. Không còn `NEEDS CLARIFICATION`.

Thư mục spec: `009-layer2-intake-bootstrap`. **Feature ID: F008** (L2-M01). F007
(`specs/008-publish-catalog-handoff`) là producer đóng; contract runtime là baseline.

## 1. Đọc ProcessingPlan: composition-root DTO, không HTTP loopback P1

**Decision**: Port Layer 2 `ProcessingPlanReader`. Adapter nằm ở
`layer2/infrastructure/layer1` chỉ nhận `ProcessingPlanView` (public DTO).
`bootstrap.py` gọi `GetProcessingPlan` (hoặc đọc đúng version, xem mục 2), map
`processing_plan_view(...)`, rồi đưa View vào adapter. Không HTTP loopback tới
`GET /api/v7/processing-plans/{plan_id}` trong P1. Endpoint HTTP F007 giữ nguyên cho
steward/demo.

Gọi reader **ngoài** transaction Layer 2: inbox persist ngắn → đóng txn → đọc plan →
txn intake (run/snapshot/outbox).

**Rationale**: Spec cấm import Layer 1 application/domain từ Layer 2; ARCH005 chỉ cho
`layer1.contracts`. HTTP loopback thêm timeout, auth `catalog:publish` (HTTP gate F007),
và vòng 127.0.0.1 không cần khi cùng process. Constitution XV: adapter trực tiếp được
khi dữ liệu vẫn qua public DTO.

**Alternatives considered**: HTTPX loopback (né dependency giả, phức tạp, sai scope).
Layer 2 SQL vào `layer1_catalog` (cấm ownership). Import `GetProcessingPlan` từ
`layer2.infrastructure` (ARCH005 fail).

## 2. Đọc đúng `processing_plan_version` (additive Layer 1, không phá F007)

**Decision**: Repository F007 hiện lấy plan theo `plan_id` rồi `ORDER BY version DESC`
(latest). F008 MUST so khớp version trên event. Thêm **đọc đúng version** trên catalog
repository Layer 1 (`get_processing_plan(tenant_id, plan_id, version)`). HTTP GET F007
không bắt buộc đổi schema. Nếu bản đúng version không có: `L2_PLAN_NOT_FOUND` hoặc
`L2_PLAN_VERSION_MISMATCH` khi latest tồn tại nhưng khác version — ưu tiên
`L2_PLAN_VERSION_MISMATCH` khi id tồn tại / version không khớp.

**Rationale**: Spec cấm “latest”. Không thêm field lên event v1.0.

**Alternatives considered**: Tin latest rồi so field (dễ queue nhầm plan SUPERSEDED).
Đổi HTTP v7 bắt buộc query param (không cần cho in-process reader).

## 3. Cầu nối outbox F007 → Celery Layer 2

**Decision**: `DispatchPublicationOutbox` đã có nhưng **chưa wire** vào worker
`catalog_publish`. F008:

1. Sau `ExecutePublication` SUCCEEDED (txn Layer 1 đã commit), worker Layer 1 gọi
   `DispatchPublicationOutbox`.
2. `PublicationOutboxSink` do bootstrap lắp: với
   `event_type == layer1.asset.published` thì `send_task` JSON
   `data_platform.layer2.intake` lên queue `layer2.intake.v1`. Event catalog_* không
   vào Layer 2 intake.
3. Sink **không** sống trong `layer1` dưới dạng import Layer 2; implementation Celery
   ở foundation queue hoặc module bootstrap-wired.
4. Layer 2 worker deserialize schema event `1.0` rồi gọi intake use case.

Duplicate broker vs outbox: F008 idempotency. F007 có thể deliver trong txn dispatcher
như hiện tại; intake idempotent chịu at-least-once. Tối ưu “deliver after L1 commit”
bằng cách gọi dispatcher **sau** `execute_publication` return (preferred wiring).

**Rationale**: Spec: không Kafka, không service mới, E2E không chỉ gọi use case Layer 2.
F007 đã có outbox rows; thiếu production sink.

**Alternatives considered**: Layer 2 poll bảng `publication_outbox_events` (đọc schema
Layer 1 — cấm). Same-thread gọi intake từ `ExecutePublication` (Layer 1 import Layer 2
— cấm). Kafka.

## 4. Hai lớp idempotency + payload hash

**Decision**: Inbox unique `(tenant_id, event_id)` + `payload_sha256` (SHA-256 over
RFC 8785 canonical JSON của event, thuật toán id `sha256-jcs-f008-event-v1`, tái sử dụng
canonicaljson đã pin). Semantic unique `(tenant_id, processing_plan_id,
processing_plan_version)` trên `ProcessingRun` effective (partial unique WHERE không
terminal-duplicate — một hàng “hiệu lực” mỗi bộ ba).

Cùng event_id + cùng hash → `DEDUPLICATED`. Cùng event_id khác hash →
`L2_IDEMPOTENCY_CONFLICT`. Hai event_id cùng semantic key → cùng `run_id`.

**Rationale**: Spec FR-IDEM. Canonical JSON đã dùng F003/F007.

**Alternatives considered**: Chỉ unique event_id (mất tamper detect). Chỉ semantic key
(mất audit hai lần giao).

## 5. Sequencing transaction Layer 2

**Decision**:

```text
1. Validate envelope tối thiểu (type/version/extra fields) in-memory — fail closed,
   có thể ghi inbox REJECTED nếu event_id parse được.
2. Txn A: upsert inbox RECEIVED (delivery key). Conflict unique → đọc hàng có sẵn.
3. Commit A.
4. Nếu hash mismatch → CONFLICT, audit, stop.
5. Nếu inbox đã ACCEPTED/DEDUP với cùng hash → return existing run (no plan re-read
   bắt buộc; MAY re-read for freshness but MUST NOT tạo run mới).
6. Plan read (no L2 txn). Transient → không commit run; retry Celery/task attempt.
7. Domain validate + route (pure).
8. Txn B: insert run+snapshot+(optional step)+layer2 outbox; inbox ACCEPTED.
   Unique semantic conflict → select existing, inbox DEDUPLICATED, no second snapshot.
9. Commit B. Không send extractor. Layer 2 outbox command ở PENDING cho F009.
```

**Rationale**: Spec FR-ATOM-002.

**Alternatives considered**: Một txn ôm plan read (giữ lock khi gọi Layer 1 — cấm).
Publish Celery extraction trong F008 (cấm, chưa extractor).

## 6. Routing P1

**Decision**: Policy file `intake-policy-f008-v1.json`: allow
`STRUCTURED_EXTRACTION` khi `asset_type` ∈ {TABLE, VIEW} (so khớp plan; catalog_kind
TABLE), `source_type == POSTGRESQL`, `trust_state == VERIFIED`, `status == READY`.
Nếu `recommended_processors` chứa `STRUCTURED_EXTRACTION` cùng processor khác: chọn
`STRUCTURED_EXTRACTION`, snapshot ghi full list. Chỉ processor ngoài allowlist:
`BLOCKED` + `L2_PROCESSOR_UNSUPPORTED`.

**Rationale**: Spec US3 AC-010 và mixed processors edge.

**Alternatives considered**: Block mọi plan đa processor (quá chặt so spec). Hard-code
trong domain không version policy.

## 7. HTTP status `/api/v1/layer2`

**Decision**: `GET /api/v1/layer2/runs/{run_id}` như spec. Không đụng `/api/v1` F001
(sources). `schema_version` response `1.0`. Auth: LocalBearer + tenant headers +
`X-Actor-ID`; seed `layer2:run:read`. Cross-tenant 404. Không POST create P1.

**Rationale**: Spec FR-API. Version path Layer 1 `vN` theo feature; Layer 2 dùng prefix
`/layer2` dưới v1 vì đây là surface đầu của layer mới.

**Alternatives considered**: `/api/v8` (lẫn với Layer 1 versioning). POST intake công
khai (cấm P1).

## 8. Migration ba namespace

**Decision**: `alembic-layer2.ini`, `migrations/layer2`, schema PostgreSQL
`layer2_processing`, version table `public.alembic_version_layer2`, revision
`f008_0001` (Alembic id ngắn giống `f007_0007`; mô tả `layer2_intake`).
`scripts/dev.py migrate` thêm bước Layer 2 sau Layer 1. `migration-status` và health
**additive** `migration_namespaces` (foundation / layer1 / layer2) — **không** thay
`supported_migration_heads` foundation-only thành chỉ `f008_0001`.

Image/Dockerfile COPY `alembic-layer2.ini` giống layer1.

**Rationale**: Spec FR-MIG; F000 health freeze foundation heads.

**Alternatives considered**: Nhét bảng Layer 2 vào `layer1_catalog` (cấm). Ghi đè
health heads (phá F000).

## 9. Architecture checker

**Decision**: Cho phép package `src/data_platform/layer2` (bỏ assert “no layer2–5
placeholders”). Vẫn cấm `layer3`–`layer5` rỗng. ARCH002 áp dụng domain/application
Layer 2. ARCH005: Layer 2 chỉ import `layer1.contracts` (và shared/foundation
contracts nếu đã được phép cùng pattern Layer 1). Fixture positive: Layer 2 application
import `layer1.contracts`. Negative: import `layer1.domain` / `layer1.infrastructure`.

Cập nhật `check_architecture.py` comment “Layer 1” → mọi `layerN`. `_FOUNDATION` rules
không đổi. Layer 2 nội bộ: api/workers → application → domain (có thể thêm ARCH004-tương
đương cho layer2 nếu chưa generic — reuse hướng import giống foundation via new rule
hoặc test riêng `tests/architecture`).

**Rationale**: Test hiện `future_layers == ()` sẽ fail khi tạo layer2.

## 10. Dependencies

**Decision**: 0 runtime library mới. Dùng FastAPI, Pydantic v2, SQLAlchemy 2, Alembic,
Celery, Redis, jsonschema, canonicaljson, pytest. Không LangGraph/Polars/Docling.

**Rationale**: Spec §20 + Constitution XV.
