# Research — F009 PostgreSQL Extraction Normalization and Quality

Mọi mục Technical Context đã khóa. Không còn `NEEDS CLARIFICATION`.

Thư mục spec: `010-postgresql-extraction-quality`. **Feature ID: F009**. F008
(`specs/009-layer2-intake-bootstrap`) là intake đóng; runtime HEAD đối chiếu specify:
`b67a509`. Contract F007/F008 **không** thêm field.

## 1. Polars / Pandera: không thêm P1

**Decision**: P1 dùng iterator Python + `unicodedata` + domain validators. Artifact
JSON Lines (NDJSON). **Không** thêm Polars, Pandera, hay DataFrame vào public contract.

**Rationale**: Gold = 10 hàng, batch 3. Constitution XV. Spec cấm mặc định Polars.
Pandera không cần khi quality rules là catalog mã lỗi ổn định trong domain.

**Alternatives considered**: Polars lazy scan (thêm pin/lock/CVE surface, dễ lộ
DataFrame). Pandera schema (trùng với QualityRule versioned). `pandas` (nặng hơn).

## 2. Queue và task structured processing

**Decision**: Queue mới `layer2.structured.v1`. Task name
`data_platform.layer2.structured_processing`. Envelope
`Layer2StructuredProcessingTaskV1` schema `1.0`, `additionalProperties: false`, chỉ
`tenant_id`, `run_id`, `command_id`, `correlation_id`, `route`, `schema_version`,
`producer`, `operation`. Worker process hiện có lắng nghe **thêm** queue này (cùng
image). Intake queue `layer2.intake.v1` không đổi.

**Rationale**: Spec cho phép task route/queue riêng; cấm Kafka/service mới. Tách queue
tránh structured job dài chặn intake.

**Alternatives considered**: Cùng queue intake (đói intake khi extract). Kafka.

## 3. Dispatcher outbox Layer 2

**Decision**: Use case `DispatchLayer2Outbox` owned Layer 2:

1. Claim concurrency-safe (`PENDING` hoặc retryable `FAILED` đã đến `available_at`) →
   `CLAIMED` (cùng pattern F007 outbox: một hàng, không publish hai effective command).
2. Commit claim.
3. `send_task` JSON task v1.0 (reference-only).
4. `SENT` sau broker confirm. Fail → `FAILED` + attempt; exhaustion → `DEAD_LETTER`.

**Wiring**:

- `IngestPublishedAsset` **không** dispatch (giữ F008: intake use case 0 extractor).
- `intake_task` **sau** ingest thành công gọi dispatcher cho `run_id` đó (F009 additive
  trên worker Layer 2, không import chéo layer).
- Task `data_platform.layer2.dispatch_outbox` drain giới hạn PENDING (recovery, demo,
  run F008 tạo trước khi F009 deploy). Không bắt buộc Celery beat P1.

Crash sau publish trước `SENT`: redelivery broker + claim lại; worker structured
idempotent theo `run_id`/`command_id`.

**Rationale**: Spec FR-DISPATCH; F008 cấm `send_task` extractor **trong intake use
case**. E2E F008 vẫn đúng nếu chỉ assert intake không đọc CRM.

**Alternatives considered**: Đổi F008 use case để publish (phá AC F008). Poll bảng
Layer 1 (cấm). Beat bắt buộc (phức tạp chưa có).

## 4. Nguồn sự thật và preflight

**Decision**: Worker load `ProcessingRun` + `WorkflowSnapshot` + `StepRun` + binding +
profile từ Layer 2 DB. So `plan_id`/`version`/`fingerprint` với snapshot. Task payload
chỉ identity. Preflight **trước** mọi `SELECT` dữ liệu. Thiếu profile cho object
(kể cả VIEW F008 đã queue) → `BLOCKED` + `L2_EXTRACTION_PROFILE_NOT_FOUND`.

**Rationale**: Spec trigger contract.

**Alternatives considered**: Tin `raw_reference` trên task (cấm). Sửa snapshot (cấm).

## 5. Controlled access: binding Layer 2, không credential Layer 1

**Decision**: Port `ControlledDataAccessPort`. Adapter
`layer2/infrastructure/postgres/` dùng **Layer 2 source binding** (file snapshot
`source-bindings-f009-v1.json`: `source_id` → `binding_id`, host/database/schema
allowlist, object allowlist, **không** password). Secret: file/env
`DATA_PLATFORM_LAYER2_SOURCE_PASSWORD_FILE` (hoặc alias tương đương) resolve **chỉ**
trong adapter. Role PostgreSQL CRM mới, ví dụ `layer2_customer_reader`: `CONNECT` +
`USAGE` schema `public` + `SELECT` **chỉ** `public.customer`. Transaction nguồn
`READ ONLY` + `REPEATABLE READ`. Identifier quote qua API an toàn của driver
(`psycopg.sql.Identifier`), projection từ profile, parameterized cursor.

MUST NOT: đọc `layer1_catalog`; import resolver Layer 1; dùng `crm_metadata_reader` /
`DATA_PLATFORM_CRM_*` của discovery nếu role rộng hơn profile; password trên plan.

Fixture SQL **additive** (`infra/fixtures/crm/` hoặc `infra/fixtures/structured/`):
`CREATE ROLE` + `GRANT` idempotent; **không** sửa im lặng `v1-schema.sql` F001 nếu có
thể tách file F009. Clean bootstrap: apply grants sau schema CRM.

**Rationale**: Spec §10; least privilege; ARCH005.

**Alternatives considered**: Tái sử dụng `crm_reader`/`crm_metadata_reader` (sai
least-privilege). HTTP gateway mới (overkill P1).

## 6. Query shape (hành vi, không nhúng SQL vào domain)

**Decision**: Application/adapter dựng câu đọc từ profile: `SELECT` đúng cột duyệt,
`WHERE` cursor `>` last committed, `ORDER BY` cursor tăng, `LIMIT` batch_size. Cấm
OFFSET khi có cursor. Cấm `SELECT *`. Gold: cursor `id`, batch_size 3.

SQL literal **không** sống trong domain package; test adapter khóa hành vi keyset.

**Rationale**: Spec query safety + gold AC-006.

**Alternatives considered**: OFFSET (vỡ resume). Dynamic SQL từ `raw_reference` (cấm).

## 7. Snapshot consistency

**Decision**: Một read-only txn nguồn bao toàn bộ extract của một attempt khi gold cho
phép (10 hàng). Lưu `source_snapshot_marker` (ví dụ `pg_snapshot_xmin` / transaction
snapshot id mà adapter ghi) trên mọi batch + manifest. Nếu không mở được snapshot
chung (timeout/budget): `BEST_EFFORT` + warning; không tuyên bố consistent.

Không giữ txn **operational** Layer 2 trong lúc đọc CRM (hai database).

**Rationale**: Spec §15; FR-EXTRACT-006.

**Alternatives considered**: Mỗi batch một txn không marker (dễ trộn). SERIALIZABLE
bắt buộc (không cần P1).

## 8. Checkpoint, attempt, optimistic lock

**Decision**:

- `StepAttempt`: mỗi lần worker bắt đầu (hoặc retry) tăng `attempt_count` trên
  `StepRun` và insert attempt row (`RUNNING` → terminal). Quy tắc: **một attempt
  active** mỗi step; retry chỉ sau terminal retryable.
- `BatchCheckpoint` commit **cùng txn operational** với artifact metadata sau khi
  object store xác nhận checksum.
- `processing_runs.optimistic_version` (integer) để hai worker không cùng
  `RUNNING`.
- Resume: đọc checkpoint; skip batch `sequence <= last_committed`.
- Orphan: object key đã ghi, chưa có hàng checkpoint → cleanup/reconcile trước khi
  ghi lại cùng logical batch (content-addressed key gồm run/step/attempt/sequence +
  hash).
- Step terminal: task redelivery trả completed, **0** query nguồn.

**Rationale**: Spec checkpoint/AC-008/AC-009.

**Alternatives considered**: Checkpoint trên CRM (cấm). Chỉ log (không resume).

## 9. Artifact staging MinIO

**Decision**: Port `ArtifactStagingPort`. Adapter S3 (`boto3` đã pin F002). Bucket
profile MinIO hiện có; prefix
`layer2/structured/{tenant_id}/{run_id}/{step_id}/`. Objects immutable. Unit: fake
in-memory cùng port. Content-type `application/x-ndjson` (extracted/normalized/
quarantine) và `application/json` (quality report, manifest). SHA-256 hex của bytes
đã ghi.

Operational DB chỉ `artifact_manifests` (id, uri, checksum, size, content_type,
record_count, versions, state).

**Rationale**: Spec §23; không platform mới.

**Alternatives considered**: Filesystem local only (không đủ acceptance giống
production). Postgres BYTEA (cấm full rows/blobs lớn).

## 10. Normalization và điện thoại

**Decision**: Pure domain `NormalizationRuleSet` version
`customer-normalize-f009-v1`. Email: trim, NFC, domain lower; format check xác định
không thêm `email-validator`. Phone: chỉ E.164 khi profile có `default_region` (gold
có/không region là hai fixture). Không thư viện `phonenumbers` P1.

**Rationale**: Slice nhỏ; spec cấm đoán country.

**Alternatives considered**: `phonenumbers` (pin/license chưa cần).

## 11. Quality policy file

**Decision**: `quality-policy-f009-v1.json`: max_quarantine_ratio `0.20`,
min_accepted_records `1`, future timestamp tolerance, rule IDs. Worker đọc version
từ profile, không hard-code threshold.

**Rationale**: Spec FR-QUALITY-004.

## 12. HTTP `v1` additive

**Decision**: Giữ path `/api/v1/layer2/...`. `schema_version` response vẫn `1.0`.
Thêm **optional** fields vào `ProcessingRunStatus` (OpenAPI liệt kê; vẫn
`additionalProperties: false`). Thêm
`GET /api/v1/layer2/runs/{run_id}/quality-report` (summary only). Seed permission
`layer2:run:read` đủ cho cả hai GET P1 (cùng conceal). Không `/api/v9`.

**Rationale**: Spec FR-API; khách chỉ đọc field cũ vẫn parse JSON.

**Alternatives considered**: `schema_version` `1.1` (không cần nếu field optional).
API v9 (cấm).

## 13. Completion event

**Decision**: Bảng `outbox_events` Layer 2: persist
`layer2.structured_processing.completed` `1.0` reference-only khi dataset `PASS` |
`PASS_WITH_WARNINGS`. State `PENDING` (F012 consume sau). F009 **không** bắt buộc
Celery publish event này P1. `FAIL` không insert completed event.

**Rationale**: Spec chuẩn bị F012; smallest slice.

**Alternatives considered**: Publish Celery ngay (chưa consumer). Gắn vào
`outbox_commands` (lẫn command extract).

## 14. Migration `f009_0002`

**Decision**: Alembic id `f009_0002`, `down_revision = f008_0001`. **Không** sửa file
`f008_0001`. `upgrade`:

- Drop `ck_processing_runs_no_running`.
- Replace status CHECKs run/step với enum F009 (giữ giá trị F008).
- Additive columns: phase, optimistic_version, attempt, checkpoint FK, disposition.
- Tables: `step_attempts`, `batch_checkpoints`, `access_attempts`,
  `artifact_manifests`, `extracted_batch_manifests`, `quality_reports`,
  `outbox_events`; outbox_commands + attempt/error/`available_at`/`updated_at`.
- Existing F008 rows: status `QUEUED` hợp lệ; version default 0; step `QUEUED`.

`downgrade`: nếu còn hàng F009 (artifact/checkpoint/event) → `RAISE EXCEPTION` yêu cầu
cleanup; không silent drop data.

**Rationale**: Spec FR-MIG; check F008 chặn `RUNNING`.

## 15. Architecture

**Decision**: Mở rộng `layer2/` : `infrastructure/postgres`, `infrastructure/staging`,
`application/use_cases` structured, `workers/structured_processing_task.py`,
`workers/dispatch_outbox_task.py`. Không `layer3`. ARCH002/005. Binding/settings
resolve chỉ infrastructure. Completion schema trong `layer2/contracts`.

**Rationale**: Constitution II/III/XV.

## 16. Dependencies runtime

**Decision**: 0 library mới. Dùng psycopg 3.3.5, boto3, Celery, Pydantic, jsonschema,
canonicaljson (checksum manifest nếu cần JCS — SHA-256 raw bytes artifact đủ P1).

**Rationale**: Spec §37.
