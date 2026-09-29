# Feature Specification: F009 — PostgreSQL Extraction Normalization and Quality

**Feature Branch**: `010-postgresql-extraction-quality` (tên nhánh mong muốn; không có
`before_specify` hook nên bước specify không đổi git branch)

**Feature ID**: `F009`

**Feature Directory**: `specs/010-postgresql-extraction-quality`

**Created**: 2026-09-29

**Status**: Draft — đã kiểm tra chất lượng đặc tả, sẵn sàng lập plan

**Input**: User description: "F009 PostgreSQL Extraction Normalization and Quality
(Structured Processing); dispatch outbox F008; controlled PostgreSQL read; keyset batch;
checkpoint; deterministic normalization; quality/quarantine; staged artifacts;
READY_FOR_ENTITY_RESOLUTION; không SUCCEEDED toàn run."

**Governing document**: [Project Constitution v1.0.0](../../.specify/memory/constitution.md)

## Feature Overview

F009 là vertical slice thứ hai của **Layer 2 — Extraction, Cleaning & Enrichment**, tương
ứng module nghiệp vụ **L2-M02 — Controlled Data Access and Structured Extraction** cộng
phần **Cleaning and Normalization** và **Data Quality Validation** cho một nguồn PostgreSQL
đại diện. Feature kế thừa repository hiện tại; không khởi tạo lại dự án; **không** tạo lại
`specs/009-layer2-intake-bootstrap` (đó là F008).

F008 đã chứng minh:

`F007 publication → layer1.asset.published → F008 intake → ProcessingRun QUEUED`

F009 tiếp tục **cùng** `ProcessingRun`, `WorkflowSnapshot` bất biến, `StepRun`
`STRUCTURED_EXTRACTION` và outbox command `enqueue_structured_extraction` đang `PENDING`.
F009 **không** tạo `ProcessingRun` mới cho cùng handoff đã được F008 xếp hàng.

Pipeline nghiệp vụ:

1. Dispatch lệnh outbox Layer 2 reference-only.
2. Worker tải trạng thái authoritative từ Layer 2 theo `tenant_id` + `run_id`.
3. Preflight: run/step/snapshot/profile/binding/schema/budget/staging.
4. Truy cập PostgreSQL read-only có kiểm soát theo extraction profile.
5. Đọc theo batch và cursor ổn định; checkpoint sau mỗi batch đã commit.
6. Chuẩn hóa từng bản ghi nguồn theo ruleset có version (không merge entity).
7. Kiểm tra chất lượng theo policy có version; quarantine record/field không đạt.
8. Ghi artifact staged bất biến (extracted, normalized, quarantine, quality, manifest).
9. Bước `STRUCTURED_EXTRACTION` kết thúc bằng trạng thái thích hợp.
10. Toàn run chuyển `READY_FOR_ENTITY_RESOLUTION` nếu quality gate bắt buộc đạt; **không**
    `SUCCEEDED`.
11. Phát event nội bộ reference-only `layer2.structured_processing.completed` schema `1.0`
    khi dataset đạt, chuẩn bị cho F012 (chưa có consumer).

### Business Outcome

Một `ProcessingRun` hợp lệ do F008 tạo, với `status=QUEUED`, `route=STRUCTURED_EXTRACTION`,
`source_type=POSTGRESQL`, asset type `TABLE`, plan `READY`, trust `VERIFIED`, snapshot bất
biến và pending `enqueue_structured_extraction`, MUST được F009 xử lý để tạo:

1. Một lần truy cập PostgreSQL read-only được kiểm soát.
2. Extracted batch có source record identity ổn định.
3. Checkpoint sau mỗi batch đã commit.
4. Normalized customer record theo ruleset có version.
5. Quality report theo policy có version.
6. Quarantine manifest cho record hoặc field không đạt.
7. Staged artifact manifest có checksum, size, record count và provenance.
8. `StepRun` hoàn thành bằng trạng thái thích hợp.
9. `ProcessingRun` ở trạng thái không-terminal `READY_FOR_ENTITY_RESOLUTION` khi gate đạt.
10. Completion event chỉ chứa reference, sẵn sàng cho F012.

`SUCCEEDED` của toàn `ProcessingRun` chỉ được dùng sau khi output cuối được Layer 3 xác nhận
trong feature tương lai. F009 MUST NOT gán trạng thái đó.

### Delivery Focus

Lần specify này ưu tiên **structured processing an toàn trên gold `public.customer`**:

- Dispatcher outbox Layer 2 (claim → publish → `SENT`).
- Task `Layer2StructuredProcessingTaskV1` strict, chỉ identity/reference.
- Cổng truy cập dữ liệu có kiểm soát thuộc Layer 2 (không credential Layer 1).
- Profile trích xuất có version; không `SELECT *`; không SQL tùy ý.
- Keyset pagination; checkpoint/resume; orphan artifact reconcile.
- Normalization xác định; value state; quality + quarantine.
- Artifact staged (S3-compatible hiện có); không hàng JSONB đầy đủ trong operational DB.
- Mở rộng status API `v1` tương thích ngược; không đổi API thành `v9`.

Chi tiết secret provider, queue name, thuật toán claim, và có/không thêm thư viện xử lý bảng
MUST được chốt ở `/plan`. Spec khóa **kết quả**, **bất biến**, **ranh giới**.

### Actors

- **Layer 2 Structured Processing Worker**: nhận task reference-only; load run/snapshot/step
  từ Layer 2; không tin dữ liệu nghiệp vụ nhúng trong task; truy cập nguồn qua cổng kiểm
  soát; extraction, normalization, quality; ghi checkpoint, manifest và chuyển trạng thái.
- **Data Engineer**: xem progress, số batch/record, tóm tắt quality, artifact reference và
  lỗi đã redact. MUST NOT xem mật khẩu, chuỗi kết nối, hoặc gửi SQL tùy ý.
- **Platform Operator**: theo dõi outbox, retry, checkpoint, dead-letter, orphan artifact;
  chạy gold fixture và demo. MUST NOT sửa trực tiếp trạng thái trong kho dữ liệu.
- **Security / Auditor**: xem access attempt, policy version, source scope, redaction và
  audit. MUST NOT xem raw customer value nếu không có quyền dữ liệu phù hợp.

### Boundary and Ownership

| Bên | Làm | Không làm |
|-----|-----|-----------|
| **F007 / L1-M09** | Publication, ProcessingPlan, `layer1.asset.published` | Extraction |
| **F008 / L2-M01** | Intake, run `QUEUED`, snapshot, step queued, outbox `PENDING` | Dispatch extractor, đọc CRM |
| **F009 / L2-M02+quality** | Dispatch, đọc nguồn kiểm soát, normalize, quality, artifact, run `READY_FOR_ENTITY_RESOLUTION` | Entity resolution, Layer 3, `SUCCEEDED` toàn run |
| **F012 (sau)** | Consume `layer2.structured_processing.completed` | Không thuộc F009 |

Layer 2 tiếp tục sở hữu: inbox F008, `ProcessingRun`, `WorkflowSnapshot`, `StepRun`, outbox
command/event Layer 2, checkpoint, artifact metadata, quality summary, access attempt, audit
xử lý.

Layer 1 tiếp tục sở hữu: catalog, credential resolver nội bộ, `layer1_catalog`, ProcessingPlan.

F009 MUST NOT: tạo run mới cho cùng plan version đã queue; sửa snapshot; đọc bảng/credential
Layer 1; import internals Layer 1; ghi database nguồn; lưu raw/normalized row đầy đủ vào
operational JSONB; thêm Kafka hoặc service mới.

## Repository Baseline

Quan sát tại bước specify (2026-09-29):

| Mục | Giá trị |
|-----|---------|
| Remote mô tả | `HuyDang05/Data-Platform` |
| Branch | `main` |
| HEAD | `b67a50908be61c415b24cd3e66af637af568a114` (`b67a509 feat: polish & cross-cutting validation`) |
| Spec F008 | `specs/009-layer2-intake-bootstrap` |
| Package | `src/data_platform/layer2` |
| Schema | `layer2_processing` |
| Migration head Layer 2 | `f008_0001` |
| Revision F009 dự kiến | `f009_0002_structured_processing`, `down_revision = f008_0001` |

F008 đã tạo: `ProcessingRun` `QUEUED`; `WorkflowSnapshot` bất biến; `StepRun`
`step_key=STRUCTURED_EXTRACTION` `QUEUED`; outbox `enqueue_structured_extraction` `PENDING`;
GET status tenant-scoped; cầu Celery F007→F008.

F008 **chưa**: dispatch/thực thi extractor; truy cập PostgreSQL CRM; normalized artifact;
quality report.

**Sai khác code so với tài liệu high-level (giữ code làm baseline, không vá F008):**

- Domain F008 cấm `ProcessingRun` `RUNNING`; migration `f008_0001` có check
  `status <> 'RUNNING'` và step chỉ `PLANNED`/`QUEUED`. F009 MUST mở rộng trạng thái bằng
  **migration additive mới**, không sửa file `f008_0001` đã merge.
- Outbox CHECK đã cho phép `CLAIMED`/`SENT`/`FAILED`/`DEAD_LETTER` nhưng runtime F008 chỉ ghi
  `PENDING` và không `send_task` extractor. F009 hoàn thiện dispatcher.
- `crm_metadata_reader` trong fixture CRM phục vụ discovery Layer 1; F009 MUST NOT dùng role
  đó làm bằng chứng least-privilege nếu phạm vi rộng hơn extraction profile.
- Tài liệu SRS/SDS Layer 2 (L2-M02, Cleaning, Quality, quy trình phát triển) **không có**
  trong repository và không đọc được bản live trong phiên specify. Baseline = code + contract
  F008 + prompt F009.

## Problem Statement

Sau F008, lệnh structured extraction nằm `PENDING` nhưng chưa có workflow thực thi, checkpoint
hay kiểm soát đọc nguồn. Nếu worker tin payload broker, đọc credential Layer 1, dùng
`SELECT *`, OFFSET, hoặc ghi raw row vào operational DB, hệ thống sẽ lộ bí mật, đọc thừa,
hoặc không resume an toàn. Nếu gán toàn run `SUCCEEDED` sau extraction, Layer 3 sẽ bị đánh
dấu xong khi chưa xác nhận lưu trữ.

F009 đóng khoảng trống: biến lệnh F008 thành xử lý có kiểm soát, quan sát được, idempotent,
và dừng đúng tại cửa entity resolution.

## User Scenarios & Testing *(mandatory)*

Mã truy vết: `F009/US1`, `F009/FR-DISPATCH-001`, `F009/AC-001`.

### User Story 1 - Dispatch queued structured-processing command (Priority: P1)

**ID**: US1

Là Platform Operator, tôi muốn pending outbox command của F008 được dispatch đúng một lần có
hiệu lực để queued run bắt đầu F009.

**Why this priority**: Không dispatch thì không có extraction; dispatch trùng phá idempotency.

**Independent Test**: Một command `PENDING` được claim và publish; chuyển `SENT`; duplicate
dispatcher hoặc crash-after-publish không tạo hai effective executions; task chỉ chứa
reference.

**Acceptance Scenarios**:

1. **F009-AC-001 — Dispatch pending command.** Given F008 đã tạo pending
   `enqueue_structured_extraction`, When dispatcher chạy, Then command được claim/publish và
   chuyển `SENT`; broker task chỉ chứa reference.
2. **F009-AC-002 — Duplicate dispatch.** Given command đã publish nhưng dispatcher crash trước
   khi cập nhật state, When command được xử lý lại, Then worker quy về cùng logical
   step/attempt và không tạo duplicate output.

---

### User Story 2 - Controlled PostgreSQL batch extraction (Priority: P1)

**ID**: US2

Là Data Engineer, tôi muốn customer records được đọc read-only theo approved profile để không
đọc thừa hoặc sửa dữ liệu nguồn.

**Why this priority**: Đây là giá trị cốt lõi L2-M02 và điều kiện an toàn nguồn.

**Independent Test**: Chỉ `public.customer` và approved fields được đọc; keyset pagination
dùng `id`; batch size 3 cho 10 rows tạo 4 batches; không DML/DDL; `public.audit_log` không bị
đọc.

**Acceptance Scenarios**:

1. **F009-AC-003 — Approved source access.** Given run hợp lệ cho `public.customer`, When
   preflight chạy, Then chỉ binding read-only của Layer 2 và object/projection đã duyệt được
   sử dụng.
2. **F009-AC-004 — Denied object.** Given raw reference hoặc profile trỏ `public.audit_log`,
   When preflight, Then step `BLOCKED` bằng `L2_SOURCE_NOT_ALLOWED` trước query.
3. **F009-AC-005 — No source mutation.** Given worker chạy full gold flow, When kiểm tra
   nguồn, Then không INSERT, UPDATE, DELETE, DDL hoặc side effect.
4. **F009-AC-006 — Keyset batching.** Given 10 customer rows, batch size 3 và cursor `id`,
   When extract, Then tạo 4 logical batches bằng keyset pagination, không dùng OFFSET.
5. **F009-AC-007 — Projection minimization.** Given approved projection gồm năm source fields,
   When query, Then không đọc field/object ngoài profile và không dùng `SELECT *`.
6. **F009-AC-010 — Snapshot consistency.** Given source read hỗ trợ consistent snapshot, When
   nhiều batch được đọc, Then manifest ghi cùng source snapshot marker và không trộn dữ liệu
   từ snapshot khác.
7. **F009-AC-011 — Schema drift.** Given required column biến mất hoặc type không tương thích,
   When preflight, Then step bị chặn/fail bằng `L2_SCHEMA_DRIFT`; không silently cast.
8. **F009-AC-012 — Optional new field.** Given source thêm column không thuộc approved
   projection, When preflight/extract, Then field không được đọc; warning nếu policy yêu cầu;
   output contract không đổi.

---

### User Story 3 - Resume từ checkpoint (Priority: P1)

**ID**: US3

Là Platform Operator, tôi muốn worker tiếp tục từ committed checkpoint sau crash mà không tạo
duplicate record hoặc artifact.

**Why this priority**: At-least-once delivery là mặc định; thiếu resume phá tính đúng đắn.

**Independent Test**: Crash sau batch 2; worker mới resume từ batch/cursor tiếp theo; final
output có đúng 10 source-record dispositions; batch 1 và 2 không bị commit lần hai.

**Acceptance Scenarios**:

1. **F009-AC-008 — Resume after checkpoint.** Given batch 1 và 2 đã commit rồi worker crash,
   When worker mới resume, Then tiếp tục từ checkpoint phù hợp và không commit lại hai batch
   đầu.
2. **F009-AC-009 — Redelivery after completion.** Given `StepRun` đã hoàn thành, When cùng
   task được giao lại, Then worker trả effective completed result, không chạy lại source query
   và không tạo artifact mới.
3. **F009-AC-019 — Artifact-store transient failure.** Given staging store tạm lỗi, When retry
   policy chạy, Then retry hữu hạn, không đọc/normalize lại committed batch không cần thiết và
   không tạo duplicate manifest.

---

### User Story 4 - Deterministic customer normalization (Priority: P1)

**ID**: US4

Là downstream processor, tôi muốn customer fields được chuẩn hóa bằng versioned rules để cùng
input tạo cùng output và vẫn giữ provenance.

**Why this priority**: Normalization không xác định phá quality và F012.

**Independent Test**: Name whitespace/Unicode; email domain casing; phone with/without region
context; optional/null/invalid distinction; cùng snapshot và ruleset tạo cùng content
fingerprint.

**Acceptance Scenarios**:

1. **F009-AC-013 — Deterministic normalization.** Given cùng extracted artifact và ruleset
   version, When normalize hai lần, Then normalized content checksum giống nhau.
2. **F009-AC-014 — Name normalization.** Given Vietnamese name có Unicode/whitespace variation,
   When normalize, Then output NFC, trim/collapse whitespace, giữ dấu và không tự title-case.
3. **F009-AC-015 — Optional value states.** Given email/phone/birth date null, missing hoặc
   invalid, When normalize, Then output phân biệt đúng value state, không biến tất cả thành
   null không nguyên nhân.

---

### User Story 5 - Quality validation and quarantine (Priority: P1)

**ID**: US5

Là Data Engineer, tôi muốn record lỗi được phân loại rõ và dataset chỉ đi tiếp khi quality
policy cho phép.

**Why this priority**: Gate sai sẽ đưa rác vào entity resolution hoặc chặn toàn bộ không cần.

**Independent Test**: Blank name bị quarantine; invalid optional email tạo warning; gold
dataset `PASS_WITH_WARNINGS`; failure fixture vượt threshold `FAIL`; dataset FAIL không phát
completion event.

**Acceptance Scenarios**:

1. **F009-AC-016 — Quality quarantine.** Given record có blank required name, When quality
   validation, Then record `QUARANTINED`, có source locator và rule ID; các record hợp lệ
   không mất.
2. **F009-AC-017 — Quality threshold failure.** Given fixture có quarantine ratio lớn hơn
   `0.20`, When dataset quality được tính, Then disposition `FAIL`, run không
   `READY_FOR_ENTITY_RESOLUTION`, không phát completed event.

---

### User Story 6 - Inspect processing result (Priority: P1)

**ID**: US6

Là Data Engineer, tôi muốn xem trạng thái, progress, quality summary và artifact references
mà không thấy raw PII hoặc credential.

**Why this priority**: Không quan sát được thì không vận hành; lộ PII phá constitution.

**Independent Test**: Tenant đúng xem được; tenant khác 404; response không chứa password,
DSN, raw rows hoặc secret; `correlation_id` giữ nguyên từ F007/F008.

**Acceptance Scenarios**:

1. **F009-AC-020 — Run state after success.** Given extraction, normalization và required
   quality gates hoàn tất, When finalization chạy, Then step `SUCCEEDED` hoặc
   `SUCCEEDED_WITH_WARNINGS`; run `READY_FOR_ENTITY_RESOLUTION`, không `SUCCEEDED`.
2. **F009-AC-021 — Tenant isolation.** Given run/artifact thuộc tenant A, When tenant B đọc
   status hoặc quality summary, Then trả 404 và không lộ resource existence.
3. **F009-AC-022 — Secret and PII safety.** Given secret canary trong source binding
   environment, When full flow chạy, Then canary không xuất hiện trong task, DB, artifact
   metadata, log, metric, audit, error hoặc API response.
4. **F009-AC-023 — No raw rows in operational DB.** Given full extraction hoàn tất, When
   inspect `layer2_processing`, Then chỉ có manifest/reference/checksum/summary; không có full
   source/normalized row payload.

---

### User Story 7 - End-to-end F007 to F009 (Priority: P1)

**ID**: US7

Là Platform Operator, tôi muốn chạy toàn bộ gold flow từ metadata publication đến normalized
artifact.

**Why this priority**: Vertical slice là Definition of Done của constitution XIV/XV.

**Independent Test**: `F007 publication → F008 QUEUED run → F009 PostgreSQL read →
normalized artifact → quality report → READY_FOR_ENTITY_RESOLUTION`. Một `ProcessingRun`; một
logical structured `StepRun`; không cross-layer internal import; không source mutation;
`correlation_id` xuyên suốt.

**Acceptance Scenarios**:

1. **F009-AC-018 — Staged artifact integrity.** Given normalized artifact được ghi, When
   manifest được commit, Then checksum, byte size, content type và record count khớp artifact
   thực tế.
2. **F009-AC-024 — End-to-end vertical slice.** Given F007 gold CRM customer asset được
   publication và F008 tạo run, When F009 xử lý pending structured command, Then một
   normalized dataset, một quality report và một structured manifest được tạo; run đạt
   `READY_FOR_ENTITY_RESOLUTION`.

---

### Edge Cases

- Run F008 `QUEUED` nhưng không có extraction profile hợp lệ cho object (kể cả VIEW đã
  queue): `BLOCKED` với mã rõ, không đoán cách đọc.
- Checkpoint profile/version khác run hiện tại: từ chối, không resume.
- Snapshot nguồn khác lúc resume: không im lặng ghép hai snapshot.
- Crash sau ghi artifact trước commit DB: phát hiện orphan, reconcile/cleanup an toàn.
- Crash sau commit trước ack: redelivery, skip batch đã commit.
- Quality `FAIL`: không completed event; run không `READY_FOR_ENTITY_RESOLUTION`.
- `L2_RECORD_QUARANTINED` là disposition record, không mặc nhiên `FAILED` toàn run.
- Step terminal không quay `RUNNING` bằng cập nhật trực tiếp.
- Binding thiếu, auth/permission denied, object ngoài allowlist: không retry mù.
- Outage nguồn hoặc artifact store tạm: retry hữu hạn.
- Worker mất trước hoàn tất: retry cùng logical run/step, không duplicate output.

## Trigger / Task Contract

F009 MUST consume logical outbox command F008:

- `command_type=enqueue_structured_extraction`
- `tenant_id`, `run_id`, `route=STRUCTURED_EXTRACTION`, `correlation_id`, `command_id`,
  `created_at`

Command và broker task chỉ chứa reference và identity. MUST NOT nhúng: credential, connection
string, SQL, raw/normalized records, full ProcessingPlan, full workflow snapshot, customer
PII.

F009 MUST định nghĩa contract máy đọc `Layer2StructuredProcessingTaskV1` (hoặc tên tương
đương đã version), schema strict, `additionalProperties=false`, `schema_version` `1.0`.

Worker MUST load trạng thái authoritative từ kho Layer 2 bằng `tenant_id` + `run_id`. Task
**không** phải nguồn sự thật cho route, plan, raw reference hoặc policy.

## Controlled Data Access

F009 MUST thêm cổng truy cập dữ liệu có kiểm soát do Layer 2 sở hữu, cung cấp hành vi:

1. Resolve opaque source binding từ `tenant_id` + `source_id`.
2. Binding thuộc đúng tenant.
3. Validate `raw_reference` theo extraction profile.
4. Chỉ source, database, schema, object và projection đã allowlist.
5. Mở kết nối bằng service identity read-only của Layer 2 hoặc controlled gateway.
6. Preflight trước khi đọc record.
7. Đọc theo batch và stable cursor.
8. Trả record, source locator, cursor và source observation metadata.
9. Không lộ credential cho domain/application.

F009 MUST NOT: đọc credential table Layer 1; import credential resolver nội bộ Layer 1; đọc
trực tiếp `layer1_catalog`; nhận password từ ProcessingPlan hoặc event F007; dùng
`crm_metadata_reader` như bằng chứng least-privilege nếu role rộng hơn profile; ghi source
database.

Bất biến demo: binding/role Layer 2-specific read-only; chỉ `CONNECT`, schema `USAGE` và
`SELECT` cần thiết; không INSERT/UPDATE/DELETE/TRUNCATE/CREATE/ALTER/DROP hay quản trị role;
giao dịch nguồn read-only; host/database/object trong allowlist; secret chỉ resolve tại
infrastructure; operational tables chỉ lưu alias/binding ID.

Chi tiết secret provider và binding file thuộc `/plan`.

## Extraction Profile

F009 MUST dùng `StructuredExtractionProfile` có version. Tối thiểu: profile ID/version;
tenant/source scope; expected database/schema/object; asset type; approved projection; stable
cursor và thứ tự; expected schema hoặc fingerprint; batch-size; maximum records/bytes/elapsed;
statement timeout; normalization ruleset version; quality-policy version; staging policy;
sensitivity label; allowed output fields; denied source fields.

Gold profile P1: object `public.customer`; projection `id`, `name`, `email`, `profile`,
`created_at`; cursor `id` tăng dần. Optional JSON paths allowlist: `profile.phone`,
`profile.birth_date`.

MUST NOT `SELECT *`. MUST NOT tự thêm field vì source xuất hiện column mới. Profile MUST NOT
chứa credential.

P1 chỉ chứng minh một PostgreSQL đại diện (synthetic CRM, gold `public.customer`, `TABLE`,
source record identity = PK `id`). Không tuyên bố hỗ trợ toàn bộ PostgreSQL.

Không thuộc gold path: table không stable cursor; composite cursor tổng quát; view tùy ý
không cursor duyệt; SQL do người dùng/agent gửi; toàn bộ type system; CDC đa run;
cross-database join.

## Query Safety

Mọi truy vấn nguồn MUST được tạo từ extraction profile, không từ raw user input.

Bắt buộc: định danh được quote an toàn bởi cơ chế driver; không nối chuỗi SQL từ
`raw_reference`; không raw WHERE/JOIN/ORDER BY/SQL fragment; chỉ đọc; projection tối thiểu;
không đọc denied object (`public.audit_log`); không field ngoài profile; không function/SP
chưa duyệt; không dùng source DB làm nơi checkpoint; không giữ giao dịch platform trong lúc
gọi nguồn; không log SQL chứa value hoặc credential; tham số phải parameterized.

Không đưa câu lệnh SQL hoàn chỉnh vào FR triển khai; gold fixture khóa hành vi keyset trên
cursor `id` (đọc phần tử sau cursor đã commit, giới hạn kích thước batch).

## Batch Extraction, Snapshot, Checkpoint

Mỗi extracted record MUST có: tenant, run, step, batch sequence, source, asset ID/version,
source record ID, source locator, cursor, observed timestamp, snapshot/watermark reference,
extracted schema version, record checksum/fingerprint, raw hoặc batch artifact reference.

Mỗi batch MUST có: batch ID, sequence, cursor start/end, record/byte count, content checksum,
profile version, snapshot marker, status, retryability, artifact reference, created/committed
timestamps.

MUST NOT lưu toàn bộ batch record trong operational JSONB.

PostgreSQL P1: ưu tiên giao dịch read-only với mức nhất quán phù hợp (snapshot lặp được khi
nguồn hỗ trợ). Mọi batch cùng run thuộc cùng logical source observation nếu nguồn hỗ trợ. Nếu
không đạt: manifest `BEST_EFFORT`, watermark, quality warning; không tuyên bố
complete/snapshot-consistent khi thiếu bằng chứng.

Checkpoint commit sau mỗi successful batch. Tối thiểu: run/step, batch sequence cuối, cursor
cuối, artifact reference/checksum, record/byte tích lũy, snapshot marker, profile version,
updated timestamp.

Worker restart resume từ checkpoint đã commit. Batch đã commit không tạo output nghiệp vụ
trùng. Checkpoint không nhúng raw records. Profile/version lệch → từ chối. Không resume ghép
hai snapshot nguồn.

## Normalization, Value States, Quality

F009 chỉ chuẩn hóa **từng** source record. MUST NOT merge nhiều customer hay canonical entity
xuyên nguồn.

**Customer ID**: bắt buộc; số nguyên dương; ổn định ở output; không suy diễn ID; không dùng
vị trí hàng khi PK tồn tại.

**Name**: NFC; trim; collapse whitespace; giữ dấu tiếng Việt; không title-case; không xóa dấu;
không sửa chính tả; rỗng sau normalize = invalid required.

**Email**: optional; phân biệt source null / missing / invalid; trim; Unicode normalize;
lowercase domain; không khẳng định đã xác minh; sai cú pháp = field issue; không bịa email.

**Phone**: từ path allowlist; optional; trim/loại formatting theo ruleset; E.164 chỉ khi
profile có country/region rõ; không đoán country; không normalize được thì giữ raw reference
+ issue.

**Birth date**: path allowlist; optional; parse theo format profile; output ISO date; không
suy diễn ngày/tháng mơ hồ; invalid = field issue.

**Created timestamp**: bắt buộc; timezone-aware; UTC ISO-8601; quá xa tương lai theo policy =
invalid.

**JSON profile**: chỉ path allowlist; không copy toàn bộ `profile`; unknown key không thành
output field; có thể schema warning theo policy.

Contract `NormalizedCustomerRecordV1` (hoặc tương đương): schema version; identity
tenant/run/step/batch/source/asset; source record ID/locator; các field đã chuẩn hóa hoặc
value state; field-level provenance; ruleset ID/version; record checksum; observed timestamp;
quality disposition.

Mỗi field truy được về source path, raw value reference hoặc hash, rule ID/version, thời điểm
biến đổi, validation outcome. Không bắt buộc lưu raw PII trong provenance nếu artifact đủ
truy vết theo policy.

Value states tối thiểu: `PRESENT`, `SOURCE_NULL`, `SOURCE_MISSING`, `INVALID`, `REDACTED`,
`NOT_APPLICABLE`.

Quality chạy sau normalize, trước khi artifact được công nhận sẵn sàng.

Nhóm rule P1: schema (required column, type, cursor); completeness (ID/name/`created_at`
bắt buộc; optional có value state); validity (ID dương, name không rỗng, format
email/phone/date, timestamp không vượt future tolerance); uniqueness (source record ID trong
effective output một run; redelivery không duplicate); consistency (checksum ổn định, cursor
đơn điệu, batch không overlap ngoài redelivery đã dedupe); freshness (observed time,
consistency level; không dùng đồng hồ hiện tại làm bằng chứng record mới).

Record disposition: `ACCEPTED`, `ACCEPTED_WITH_WARNINGS`, `QUARANTINED`, `REJECTED_DUPLICATE`.

Dataset disposition: `PASS`, `PASS_WITH_WARNINGS`, `FAIL`.

Gold policy: thiếu/incompatible required column hoặc thiếu cursor = hard fail; invalid
ID/name/`created_at` = quarantine record; invalid optional email/phone/birth date = field
issue, record có thể `ACCEPTED_WITH_WARNINGS`; max quarantine ratio P1 `0.20`; min accepted
records `1`; vượt ratio → dataset `FAIL`; chỉ `PASS` hoặc `PASS_WITH_WARNINGS` mới
`READY_FOR_ENTITY_RESOLUTION`; `FAIL` không completed event.

Threshold nằm trong quality policy có version, không rải rác trong worker.

Gold fixture F009 **riêng**, không sửa im lặng fixture F008. Tối thiểu 10 customer rows: clean;
tên Việt dư khoảng trắng; Unicode cần NFC; email uppercase domain + trim; source-null email;
phone có formatting + region; phone thiếu region; invalid email; blank name quarantine;
future `created_at` hoặc invalid optional birth date. `batch_size=3` → 4 logical batches; 9
giữ normalized; 1 quarantine required; dataset `PASS_WITH_WARNINGS`. Thêm failure fixture
quarantine > `0.20` → `FAIL`. Expectations đóng băng: values, issue codes, counts, checksums.

## Artifacts, Manifest, Completion Event

F009 MUST tạo artifact qua cổng staging thuộc Layer 2. PoC: S3-compatible MinIO đã có; không
thêm platform lưu trữ mới; unit test MAY fake in-memory/local; acceptance giống production
MUST cùng contract. Artifact bất biến theo reference/version/content hash.

Tối thiểu: extracted batch (hoặc references); normalized dataset; quarantine; quality report;
structured processing manifest.

Operational PostgreSQL chỉ lưu: artifact ID/reference, checksum, size, content type, record
count, schema/ruleset/policy version, creation state, provenance summary.

Staging chưa phải Layer 3 durable storage. F009 MUST NOT tuyên bố Layer 3 hoàn thành.

`StructuredProcessingManifestV1`: schema version; tenant; run/step; plan ID/version/fingerprint;
asset; source ID/type; snapshot/consistency; profile/ruleset/policy versions; counts (batch,
source, accepted, warning, quarantined, duplicate); artifact references; checksums; total
bytes; started/finished; correlation; dataset disposition; limitations/warnings. Manifest,
task và event MUST NOT chứa connection string hoặc credential.

Khi quality gate bắt buộc đạt, F009 MUST tạo event nội bộ reference-only
`layer2.structured_processing.completed` schema `1.0`: event ID/type/version; producer;
tenant; run/step; asset ID/version; plan ID/version; structured manifest reference;
normalized artifact reference; quality report reference; dataset disposition; checksums;
occurred at; correlation. MUST NOT nhúng normalized records. Chưa cần consumer F012. Dataset
`FAIL` MUST NOT phát event này.

## State Machine

### ProcessingRun (mở rộng F008)

`QUEUED`, `RUNNING`, `RETRYING`, `PARTIAL`, `READY_FOR_ENTITY_RESOLUTION`, `BLOCKED`,
`FAILED`, `CANCEL_REQUESTED`, `CANCELLED`.

Happy path: `QUEUED → RUNNING → READY_FOR_ENTITY_RESOLUTION`.

F009 MUST NOT chuyển toàn run thành `SUCCEEDED`.

F008 vẫn giữ `RECEIVED`/`VALIDATING`/`PLANNED` trên model; F009 không yêu cầu intake tạo run
mới qua các trạng thái đó.

### StepRun `STRUCTURED_EXTRACTION`

`QUEUED`, `PREFLIGHT`, `RUNNING`, `CHECKPOINTED`, `RETRYING`, `SUCCEEDED`,
`SUCCEEDED_WITH_WARNINGS`, `PARTIAL`, `BLOCKED`, `FAILED`, `CANCELLED`.

Step terminal MUST NOT quay `RUNNING` bằng direct update. Retry tạo attempt mới hoặc tăng
attempt theo quy tắc nhất quán — chi tiết `/plan`. MUST NOT tạo `StepRun` thứ hai nếu F008 đã
tạo bước này.

Phase: `PREFLIGHT`, `EXTRACTING`, `NORMALIZING`, `QUALITY_VALIDATION`, `STAGING`, `COMPLETE`.

## Retry Classification

Retryable: source connection timeout; network tạm; PostgreSQL availability tạm; artifact store
tạm; broker publish failure; worker lost trước hoàn tất; serialization conflict an toàn.

Không retry mù: binding không tồn tại; tenant mismatch; object ngoài allowlist; credential
invalid; permission denied; required schema drift; missing stable cursor; invalid extraction
profile; quality gate do dữ liệu; artifact checksum mismatch chưa điều tra; contract version
unsupported.

Retry hữu hạn; attempt count; backoff/jitter; cùng logical run và step; không duplicate
batch/output; không đổi workflow snapshot.

## Error Catalog

Mỗi mã MUST có trigger, retryability và outcome quan sát được; message redact.

| Code | Trigger (tóm tắt) | Retry | Outcome điển hình |
|------|-------------------|-------|-------------------|
| `L2_EXTRACTION_COMMAND_INVALID` | Command/task sai schema hoặc thừa field | Không | Không bắt đầu đọc nguồn |
| `L2_RUN_NOT_QUEUED` | Run không ở trạng thái hợp lệ để bắt đầu F009 | Không | Step/run `BLOCKED` hoặc từ chối task |
| `L2_STEP_NOT_QUEUED` | Step structured không `QUEUED` khi bắt đầu | Không | Từ chối; không tạo step thứ hai |
| `L2_WORKFLOW_SNAPSHOT_MISSING` | Thiếu snapshot bất biến | Không | `BLOCKED` |
| `L2_EXTRACTION_PROFILE_NOT_FOUND` | Không có profile cho object | Không | `BLOCKED`; không đoán đọc |
| `L2_EXTRACTION_PROFILE_MISMATCH` | Profile không khớp snapshot/plan/source | Không | `BLOCKED` |
| `L2_SOURCE_BINDING_NOT_FOUND` | Binding không tồn tại | Không | `BLOCKED` |
| `L2_SOURCE_NOT_ALLOWED` | Object/field ngoài allowlist (ví dụ `audit_log`) | Không | `BLOCKED` trước query |
| `L2_SOURCE_UNAVAILABLE` | Nguồn tạm không sẵn sàng | Có, hữu hạn | `RETRYING` |
| `L2_SOURCE_AUTH_DENIED` | Xác thực binding thất bại | Không | `BLOCKED`/`FAILED` |
| `L2_SOURCE_PERMISSION_DENIED` | Không đủ SELECT trên object duyệt | Không | `BLOCKED`/`FAILED` |
| `L2_REFERENCE_INVALID` | `raw_reference` không đúng cấu trúc hỗ trợ | Không | `BLOCKED` |
| `L2_SCHEMA_DRIFT` | Required column mất hoặc type không tương thích | Không | Chặn/fail; không silent cast |
| `L2_STABLE_CURSOR_REQUIRED` | Không có cursor ổn định | Không | `BLOCKED` |
| `L2_QUERY_TIMEOUT` | Vượt statement timeout | Theo phân loại tạm vs budget | Retry hoặc `L2_BUDGET_EXCEEDED` |
| `L2_RESPONSE_TOO_LARGE` | Batch/bytes vượt profile | Không (policy) | `BLOCKED`/`FAILED` |
| `L2_BUDGET_EXCEEDED` | Records/bytes/elapsed vượt budget | Không | `PARTIAL`/`FAILED` theo policy |
| `L2_CHECKPOINT_INVALID` | Checkpoint lệch profile/snapshot | Không | Không resume sai |
| `L2_BATCH_CHECKSUM_MISMATCH` | Checksum batch không khớp | Không mù | Điều tra; không silent overwrite |
| `L2_NORMALIZATION_FAILED` | Ruleset không áp dụng được ở mức hệ thống | Không | Step fail; không bịa giá trị |
| `L2_QUALITY_GATE_FAILED` | Dataset `FAIL` theo policy | Không | Không completed event; không `READY_FOR_ENTITY_RESOLUTION` |
| `L2_RECORD_QUARANTINED` | Record-level quarantine | Không (record) | Không mặc nhiên fail toàn run |
| `L2_ARTIFACT_WRITE_FAILED` | Ghi staging thất bại | Có nếu transient | Retry hữu hạn |
| `L2_ARTIFACT_CHECKSUM_MISMATCH` | Checksum artifact không khớp | Không mù | Không công nhận artifact |
| `L2_STRUCTURED_TASK_CONFLICT` | Hai effective execution cùng logical command | Không | Dedup; audit |
| `L2_INTERNAL_ERROR` | Lỗi không phân loại | Theo nền tảng | Không duplicate output |

## Security / Privacy

- Tenant isolation mọi lookup status, quality summary, artifact metadata.
- Conceal cross-tenant (404, không lộ tồn tại).
- 0 credential/connection string/secret canary trong task, DB, artifact metadata, log, metric,
  audit, error, API.
- Log MUST NOT chứa row value, email, phone, profile JSON, credential, SQL parameter value.
- Auditor không xem raw customer nếu thiếu quyền dữ liệu.
- Data Engineer không gửi arbitrary SQL.
- 0 LLM/agent trong F009 (xử lý xác định).

## Data Ownership

Schema `layer2_processing`; migration namespace Layer 2; không join durable xuyên layer; không
ghi Layer 1; artifact object store qua cổng Layer 2; nguồn CRM chỉ đọc.

## Observability

Telemetry tối thiểu: outbox pending/claimed/sent/failed/dead-letter; source connection/preflight
duration; query count; batch count; rows/bytes extracted; checkpoint count; retry count;
normalization duration; quality issue count theo rule; accepted/quarantined/duplicate;
artifact bytes/write duration; current run/step state; `correlation_id` xuyên F007/F008/F009.

F009 MUST đo baseline rows/second, bytes/second, batch duration và memory cho demo; **không**
đặt SLO production trong spec này.

## Requirements *(mandatory)*

### Functional Requirements

#### Dispatch and task

- **FR-DISPATCH-001**: Dispatcher MUST chỉ lấy command `PENDING` hoặc `FAILED` retryable;
  claim an toàn đồng thời; không publish cùng logical command thành hai effective executions.
- **FR-DISPATCH-002**: Sau xác nhận broker, command MUST `SENT`. Publish thất bại MUST lưu
  attempt/error và retry hữu hạn; exhaustion MUST `DEAD_LETTER`.
- **FR-DISPATCH-003**: Crash sau publish trước `SENT` MAY redeliver; worker MUST idempotent.
- **FR-DISPATCH-004**: Dispatch MUST NOT tạo `ProcessingRun` mới hay command thứ hai cho cùng
  `(tenant_id, run_id, command_type)`.
- **FR-DISPATCH-005**: Task `Layer2StructuredProcessingTaskV1` MUST strict, reference-only,
  không PII/credential/SQL/raw rows/full plan/snapshot.
- **FR-DISPATCH-006**: Nguồn sự thật là kho Layer 2 theo `tenant_id` + `run_id`, không phải
  payload broker.

#### Access and preflight

- **FR-ACCESS-001**: Truy cập nguồn MUST qua cổng kiểm soát Layer 2; credential chỉ resolve ở
  infrastructure.
- **FR-ACCESS-002**: Binding MUST đúng tenant/source; object/projection MUST allowlist.
- **FR-ACCESS-003**: Kết nối MUST read-only theo bất biến demo (không DML/DDL/role-admin).
- **FR-ACCESS-004**: MUST NOT đọc credential/catalog nội bộ Layer 1 hay dùng password từ plan
  hoặc event F007.
- **FR-ACCESS-005**: `crm_metadata_reader` MUST NOT được dùng làm bằng chứng least-privilege
  nếu rộng hơn profile.
- **FR-ACCESS-006**: Preflight MUST kiểm tra: run tồn tại và đúng tenant; trạng thái hợp lệ
  bắt đầu F009; route `STRUCTURED_EXTRACTION`; snapshot tồn tại và không đổi; step
  `STRUCTURED_EXTRACTION` tồn tại; plan ID/version/fingerprint khớp snapshot; source
  `POSTGRESQL`; `raw_reference` cấu trúc hỗ trợ; binding; database/schema/object allowlist;
  projection không rỗng; stable cursor; schema tương thích profile; connection read-only;
  budget hợp lệ; staging ghi được.
- **FR-ACCESS-007**: Preflight thất bại MUST NOT đọc record nguồn.
- **FR-ACCESS-008**: Thiếu extraction profile hợp lệ MUST `BLOCKED` mã rõ, không đoán đọc.

#### Extract, query, snapshot

- **FR-EXTRACT-001**: Query MUST sinh từ profile; parameterized; không SQL fragment từ user;
  không `SELECT *`; không OFFSET khi có stable cursor.
- **FR-EXTRACT-002**: Gold P1 MUST đọc `public.customer` theo cursor `id`, batch size 3, 10
  hàng → 4 logical batches.
- **FR-EXTRACT-003**: MUST NOT đọc `public.audit_log` hay field ngoài profile.
- **FR-EXTRACT-004**: Mỗi record/batch MUST mang identity, locator, cursor, checksum và
  artifact reference theo mục Batch.
- **FR-EXTRACT-005**: Manifest MUST ghi snapshot/consistency; không tuyên bố consistent khi
  thiếu bằng chứng; không trộn snapshot.
- **FR-EXTRACT-006**: MUST NOT giữ giao dịch operational Layer 2 mở khi đọc nguồn.
- **FR-EXTRACT-007**: Column mới ngoài projection MUST không được đọc; output contract không
  đổi.

#### Checkpoint

- **FR-CHECKPOINT-001**: Checkpoint MUST commit sau mỗi batch thành công với các trường tối
  thiểu đã nêu.
- **FR-CHECKPOINT-002**: Resume MUST từ checkpoint; không duplicate output đã commit.
- **FR-CHECKPOINT-003**: Checkpoint lệch profile/snapshot MUST bị từ chối.
- **FR-CHECKPOINT-004**: Orphan artifact sau crash MUST được phát hiện và reconcile/cleanup
  an toàn.
- **FR-CHECKPOINT-005**: Redelivery sau step hoàn thành MUST không query nguồn lại và không
  tạo artifact mới.

#### Normalization

- **FR-NORM-001**: Normalization MUST từng record, deterministic theo ruleset version, không
  merge entity.
- **FR-NORM-002**: Rule P1 ID/name/email/phone/birth date/`created_at`/JSON profile MUST như
  mục Normalization.
- **FR-NORM-003**: Value states MUST phân biệt `PRESENT`/`SOURCE_NULL`/`SOURCE_MISSING`/
  `INVALID`/`REDACTED`/`NOT_APPLICABLE`.
- **FR-NORM-004**: Mỗi field MUST có provenance (path, raw reference/hash, rule version,
  outcome).
- **FR-NORM-005**: Cùng extracted artifact và ruleset MUST cùng normalized content checksum.

#### Quality

- **FR-QUALITY-001**: Quality MUST sau normalize, trước công nhận artifact sẵn sàng.
- **FR-QUALITY-002**: Rule schema/completeness/validity/uniqueness/consistency/freshness P1
  MUST được áp dụng.
- **FR-QUALITY-003**: Disposition record và dataset MUST theo catalog đã nêu.
- **FR-QUALITY-004**: Threshold MUST trong quality policy có version (gold: quarantine ratio
  `0.20`, min accepted `1`).
- **FR-QUALITY-005**: Dataset `FAIL` MUST NOT `READY_FOR_ENTITY_RESOLUTION` và MUST NOT phát
  completed event.
- **FR-QUALITY-006**: `L2_RECORD_QUARANTINED` MUST NOT tự fail toàn run.

#### Artifacts and events

- **FR-ARTIFACT-001**: Artifact MUST qua cổng staging Layer 2; bất biến theo hash; tái sử dụng
  object store hiện có.
- **FR-ARTIFACT-002**: Operational DB MUST chỉ metadata/reference/checksum/summary, không full
  rows.
- **FR-ARTIFACT-003**: Manifest `StructuredProcessingManifestV1` MUST đủ trường đã nêu; không
  secret.
- **FR-ARTIFACT-004**: Checksum/size/content type/record count MUST khớp artifact khi commit
  manifest.
- **FR-ARTIFACT-005**: Completed event `layer2.structured_processing.completed` `1.0` MUST
  reference-only khi dataset đạt; không records.

#### State and API

- **FR-STATE-001**: Run MUST hỗ trợ các trạng thái F009 đã liệt kê; happy path kết thúc
  `READY_FOR_ENTITY_RESOLUTION`.
- **FR-STATE-002**: F009 MUST NOT gán toàn run `SUCCEEDED`.
- **FR-STATE-003**: Step MUST hỗ trợ trạng thái và phase đã liệt kê; không tạo step structured
  thứ hai; terminal không đảo `RUNNING` trực tiếp.
- **FR-STATE-004**: F009 MUST dùng lại run/snapshot/step/outbox F008, không tạo run mới cho
  cùng semantic key.
- **FR-API-001**: Giữ API Layer 2 `v1`; mở rộng backward-compatible GET run status với field
  optional: phase, current step, step status, attempt count, committed batch count, extracted
  record count, accepted/quarantined/warning, dataset disposition, artifact/quality
  references, last checkpoint, last redacted error.
- **FR-API-002**: MAY thêm `GET /api/v1/layer2/runs/{run_id}/quality-report` chỉ summary/
  count/disposition/reference, không raw rows.
- **FR-API-003**: Tenant khác MUST conceal (404). `correlation_id` MUST xuyên suốt.

#### Security, observability, migration, architecture

- **FR-SEC-001**: 0 secret canary/credential/DSN trong mọi bề mặt quan sát được.
- **FR-SEC-002**: Log MUST NOT chứa PII hàng, SQL value, credential.
- **FR-SEC-003**: Access attempt MUST ghi nhận được cho auditor (không raw PII).
- **FR-OBS-001**: Telemetry tối thiểu theo mục Observability; correlation xuyên biên.
- **FR-OBS-002**: Baseline throughput/memory MUST được đo; không dùng làm gate production.
- **FR-MIG-001**: Migration mới `f009_0002_structured_processing`, `down_revision = f008_0001`,
  schema `layer2_processing`; không namespace mới; không sửa `f008_0001`; không nối Layer 1.
- **FR-MIG-002**: MUST hỗ trợ dữ liệu F008 hiện có; MUST gỡ/thay check F008 cấm `RUNNING` và
  mở rộng check step/outbox bằng revision mới.
- **FR-MIG-003**: Downgrade khi còn dữ liệu F009 MUST fail rõ hoặc yêu cầu cleanup được ghi;
  không silent data loss.
- **FR-ARCH-001**: Modular monolith; cùng image/worker container; MAY thêm task route/queue
  structured processing; MUST NOT Kafka hay service mới.
- **FR-ARCH-002**: Domain/application không import framework hạ tầng; không import internals
  Layer 1; ARCH005 pass; không abstraction mọi database khi mới một use case PostgreSQL.
- **FR-ARCH-003**: Polars/Pandera MUST NOT được mặc định đã có. `/plan` research nhu cầu;
  nếu thêm MUST pin, lockfile, không lộ DataFrame ra public contract.

### Key Entities

- **StructuredExtractionProfile**: profile đọc nguồn có version, projection, cursor, budget,
  ruleset/policy version; không credential.
- **SourceBindingReference**: alias binding opaque theo tenant/source; không secret.
- **AccessAttempt**: lần thử kết nối/preflight/đọc; phục vụ audit.
- **StructuredProcessingTask**: lệnh broker reference-only.
- **ProcessingRun (extension)**: thêm trạng thái/phase F009; không `SUCCEEDED` toàn run.
- **StepRun (extension)**: bước `STRUCTURED_EXTRACTION` F008; thêm execution/phase.
- **StepAttempt**: lần thử thực thi; quy tắc tăng attempt thuộc `/plan`.
- **BatchCheckpoint**: tiến độ đã commit; không raw rows.
- **ExtractedBatchManifest**: metadata một batch đã extract.
- **ArtifactManifest**: reference artifact staged + checksum/size.
- **NormalizationRuleSet**: ruleset có version.
- **NormalizedCustomerRecord**: bản ghi khách sau chuẩn hóa + value state.
- **FieldProvenance**: truy vết field về nguồn và rule.
- **QualityRule** / **QualityIssue** / **QualityReport**: policy, phát hiện, báo cáo.
- **QuarantineManifest**: record/field không đạt.
- **StructuredProcessingManifest**: tóm tắt run structured.
- **StructuredProcessingCompletedEvent**: event nội bộ reference-only cho F012.

Chi tiết cột ORM thuộc `/plan`.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% gold F008 queued runs hợp lệ được F009 xử lý đúng một lần có hiệu lực.
- **SC-002**: 10 gold customer rows được đọc trong đúng 4 logical batches với batch size 3.
- **SC-003**: 0 truy vấn dùng `SELECT *`; 0 mutation nguồn; 0 truy cập object/field bị cấm.
- **SC-004**: 0 duplicate normalized record trong kiểm thử redelivery/crash.
- **SC-005**: 100% batch đã commit có checkpoint và artifact checksum.
- **SC-006**: 100% normalized field có source path/raw reference và rule version.
- **SC-007**: Cùng input bất biến và ruleset tạo cùng normalized content checksum.
- **SC-008**: Gold dataset khớp counts/disposition đóng băng; failure dataset vượt threshold
  luôn `FAIL`.
- **SC-009**: 0 raw batch/normalized dataset trong thông điệp hàng đợi hoặc operational JSONB.
- **SC-010**: 0 credential/connection string/secret canary trên bề mặt quan sát được.
- **SC-011**: 100% truy vấn cross-tenant bị conceal.
- **SC-012**: E2E F007 → F008 → F009 tạo đúng một run và một effective structured result;
  run `READY_FOR_ENTITY_RESOLUTION`, không `SUCCEEDED`.
- **SC-013**: Kiểm thử hồi quy F000–F008 tiếp tục đạt; không import nội bộ xuyên layer.
- **SC-014**: Vòng đời migration Layer 2: upgrade, lặp upgrade, ràng buộc và head
  `f009_0002_structured_processing` đạt.

Không đưa throughput/latency production chưa benchmark thành tiêu chí giả.

## Gold Fixtures

Fixture F009 MUST độc lập với việc im lặng sửa gold F008.

1. `valid-customer-batches`
2. `duplicate-structured-task`
3. `outbox-crash-after-publish`
4. `worker-crash-after-batch-2`
5. `redelivery-after-completion`
6. `denied-audit-log`
7. `projection-minimization`
8. `source-binding-missing`
9. `source-auth-denied`
10. `source-permission-denied`
11. `source-temporary-unavailable`
12. `required-column-missing`
13. `incompatible-column-type`
14. `optional-column-added`
15. `stable-cursor-missing`
16. `batch-checksum-mismatch`
17. `artifact-write-transient`
18. `artifact-checksum-mismatch`
19. `normalization-unicode-whitespace`
20. `email-null-invalid`
21. `phone-region-known-unknown`
22. `invalid-required-name`
23. `quality-pass-with-warnings`
24. `quality-threshold-fail`
25. `cross-tenant-quality-status`
26. `secret-canary`
27. `f007-f008-f009-e2e`

## In Scope / Out of Scope

### In scope

- Dispatch outbox F008 structured-processing.
- Task reference-only.
- Controlled PostgreSQL read và Layer 2 read-only binding.
- Extraction profile; preflight; keyset batch; checkpoint/resume.
- Extracted batch manifest; deterministic customer normalization; field provenance.
- Quality validation; quarantine; staged artifacts; quality report; structured manifest.
- Completion event contract.
- Mở rộng state ProcessingRun/StepRun; migration additive Layer 2.
- Status API `v1` tương thích ngược; gold fixtures/demo.
- Unit, contract, architecture, integration, E2E, security, migration, data-quality tests.

### Out of scope

- Tạo lại F008 intake; tạo `ProcessingRun` mới từ ProcessingPlan; đổi F007 event/plan.
- Đọc bảng hoặc credential Layer 1.
- MySQL/MongoDB; PDF/DOCX/OCR; REST/MCP extraction; CDC đa run; SQL engine tổng quát;
  arbitrary SQL; cross-table join.
- Entity resolution/sameAs; merge hai customer; Customer 360; fuzzy matching; RapidFuzz.
- LLM/agent; LangGraph; embedding/vector; HITL UI; CuratedDataPackage; Layer 3 handoff.
- Kafka; service/container độc lập mới; tuyên bố hiệu năng production.
- Lưu raw records trong operational PostgreSQL.

## Assumptions

- HEAD specify = `b67a50908be61c415b24cd3e66af637af568a114` trên `main`; nếu code đổi sau
  commit này, `/plan` MUST đọc lại runtime.
- F008 runtime là khung bắt buộc: không sửa intake contract hay ownership để “khớp SDS”.
- SDS/SRS Layer 2 (L2-M02, Cleaning, Quality, quy trình) không có trong repo phiên này;
  yêu cầu nghiệp vụ lấy từ prompt F009 + constitution + code F008.
- Gold object P1 là `public.customer` trên synthetic CRM hiện có; F008 có thể queue VIEW
  khác — F009 BLOCKED nếu không có profile.
- MinIO profile hiện có đủ cho staging PoC.
- Auth local F000 (bearer + actor) đủ cho status/quality GET; không Keycloak P1.
- Retry budget số học = platform default trừ khi policy version nêu khác.
- `CANCEL_REQUESTED`/`CANCELLED` có trong model; API hủy công khai không bắt buộc P1.
- Không mặc định cài Polars; `/plan` quyết định streaming Python vs thư viện bảng.
- F009 không cần LangGraph, Pandera (trừ khi `/plan` chứng minh quality abstraction hiện có
  không đủ), Docling, OCR, RapidFuzz, sentence-transformers, OpenLineage SDK.
- Completed event chưa có consumer; schema vẫn phải ổn định cho F012.

### Dependencies

- F008: run `QUEUED`, snapshot, step, outbox `PENDING`, GET status, cầu F007.
- F007: gold CRM customer publication (E2E).
- F000: Compose, dual Postgres, Redis, MinIO profile, quality gate.
- Constitution v1.0.0; architecture checker ARCH005.
- Stack pin hiện có (Python 3.12.11, psycopg, SQLAlchemy, Alembic, Celery, Redis, boto3,
  Pydantic v2, PostgreSQL 17).

### Risks

- Check `status <> 'RUNNING'` trên `f008_0001`: nếu `/plan` quên thay bằng revision F009,
  không thể bắt đầu extraction.
- SDS khóa luận có thể mô tả CDC, join, hoặc `SUCCEEDED` sớm — spec này cố ý hẹp hơn; risk
  reviewer đối chiếu SDS chứ không repo.
- Role CRM hiện tại quá rộng: nếu demo tái sử dụng `crm_metadata_reader`, least-privilege
  bị phá — `/plan` MUST tách binding Layer 2.
- Snapshot PostgreSQL không đạt: dễ tuyên bố sai completeness.
- Orphan object trên MinIO nếu reconcile thiếu.
- Thêm Polars không cần thiết làm phình dependency (Principle XV).

## Constitution Check

Đầu vào cho plan; không sửa constitution.

| Principle | Áp dụng F009 |
|-----------|----------------|
| I Modular Monolith First | Cùng repo/image; không service mới |
| II Layer/Module Boundary | Worker/API → application → domain; cổng access/staging |
| III Không phụ thuộc trực tiếp | Không internals Layer 1; chỉ contract công khai |
| IV Data ownership | Additive `layer2_processing`; không ghi Layer 1 |
| V Contract first | Task, manifest, completed event versioned + tests |
| VI Handoff | Consume F008; công bố artifact+event cho F012; chưa Layer 3 |
| VII Provenance/version | Field provenance, checksum, snapshot marker, immutable artifact |
| VIII Human-governed AI | Không LLM; quality deterministic |
| IX Agent scoped | Không agent/tool SQL tùy ý |
| X Secure by design | Read-only binding, tenant conceal, no secret, no PII in logs |
| XI Idempotent/recoverable | Outbox claim, checkpoint, retry matrix |
| XII Testable | 27 fixtures, E2E F007–F009, security canary |
| XIII Observable | Correlation xuyên; metrics processing |
| XIV Spec before implementation | Specify only; chưa code |
| XV Smallest complete slice | Một TABLE PostgreSQL; không platform theater |

## Definition of Done

F009 hoàn thành khi:

- Pending F008 command được dispatch qua outbox an toàn.
- PostgreSQL access thật sự read-only và allowlisted.
- Gold customer được đọc theo keyset batches.
- Crash/resume không tạo duplicate.
- Normalization deterministic và có provenance.
- Quality policy tạo đúng disposition/quarantine.
- Normalized artifact và manifest có checksum.
- Run `READY_FOR_ENTITY_RESOLUTION`, không false `SUCCEEDED`.
- Completed event chỉ chứa reference.
- Không raw row trong queue/operational DB.
- Không secret/credential leakage.
- Hồi quy F007/F008 đạt; E2E F007 → F008 → F009 đạt.
- Migration head Layer 2 là `f009_0002_structured_processing`.
- Quality, contract, architecture, integration, E2E, security và migration tests đạt.
- Demo chạy được từ clean checkout.
- Acceptance report và version matrix được cập nhật.

Không thuộc DoD F009: entity resolution, Layer 3, Kafka, Polars mặc định, UI review, đổi
contract F007.

Bước specify này: chưa code, chưa migration, chưa dependency, chưa package mới, chưa chỉnh
Compose, chưa lockfile, chưa implementation plan.

## Source References

- **SRC-01 — Prompt F009**: phạm vi, AC, fixture, error catalog, state machine, gold policy.
- **SRC-02 — Constitution v1.0.0**.
- **SRC-03 — F008**: `specs/009-layer2-intake-bootstrap/{spec,plan,research,data-model}.md`,
  `contracts/layer2-intake-task.schema.json`.
- **SRC-04 — Runtime F008**: `src/data_platform/layer2/domain/{processing_run,run_states,
  workflow_snapshot,outbox}.py`, `ingest_published_asset.py`, `intake_store.py`,
  `infrastructure/db/{models,repository}.py`, `migrations/layer2/versions/f008_0001_layer2_intake.py`.
- **SRC-05 — CRM fixtures**: `infra/fixtures/crm/v1-schema.sql`, `gold-metadata-v1.json`.
- **SRC-06 — SDS/SRS Layer 2**: không có file trong repo phiên specify; không bịa field runtime.

## Traceability

| User Story | Functional Requirement | Acceptance Criterion | Gold Fixture | Test level |
|------------|------------------------|----------------------|--------------|------------|
| US1 | FR-DISPATCH-001–006 | F009-AC-001 | `valid-customer-batches`, outbox path | integration |
| US1 | FR-DISPATCH-003, FR-CHECKPOINT-005 | F009-AC-002 | `outbox-crash-after-publish`, `duplicate-structured-task` | integration |
| US2 | FR-ACCESS-001–007, FR-EXTRACT-001–003 | F009-AC-003 | `valid-customer-batches` | integration |
| US2 | FR-ACCESS-002, FR-EXTRACT-003 | F009-AC-004 | `denied-audit-log` | unit/integration |
| US2 | FR-ACCESS-003 | F009-AC-005 | gold E2E | e2e/security |
| US2 | FR-EXTRACT-002 | F009-AC-006 | `valid-customer-batches` | integration |
| US2 | FR-EXTRACT-001, FR-EXTRACT-007 | F009-AC-007 | `projection-minimization`, `optional-column-added` | integration |
| US2 | FR-EXTRACT-005 | F009-AC-010 | `valid-customer-batches` | integration |
| US2 | FR-ACCESS-006, FR-EXTRACT-007 | F009-AC-011 | `required-column-missing`, `incompatible-column-type` | integration |
| US2 | FR-EXTRACT-007 | F009-AC-012 | `optional-column-added` | integration |
| US3 | FR-CHECKPOINT-001–004 | F009-AC-008 | `worker-crash-after-batch-2` | integration |
| US3 | FR-CHECKPOINT-005 | F009-AC-009 | `redelivery-after-completion` | integration |
| US3 | FR-DISPATCH retry + artifact | F009-AC-019 | `artifact-write-transient` | integration |
| US4 | FR-NORM-001–005 | F009-AC-013 | `normalization-unicode-whitespace` | unit |
| US4 | FR-NORM-002 | F009-AC-014 | `normalization-unicode-whitespace` | unit |
| US4 | FR-NORM-003 | F009-AC-015 | `email-null-invalid`, `phone-region-known-unknown` | unit |
| US5 | FR-QUALITY-001–006 | F009-AC-016 | `invalid-required-name`, `quality-pass-with-warnings` | unit/data-quality |
| US5 | FR-QUALITY-005 | F009-AC-017 | `quality-threshold-fail` | data-quality |
| US6 | FR-STATE-001–002, FR-API-001 | F009-AC-020 | `quality-pass-with-warnings` | contract |
| US6 | FR-API-003 | F009-AC-021 | `cross-tenant-quality-status` | security |
| US6 | FR-SEC-001–002 | F009-AC-022 | `secret-canary` | security |
| US6 | FR-ARTIFACT-002 | F009-AC-023 | gold full flow | integration |
| US7 | FR-ARTIFACT-004 | F009-AC-018 | gold artifacts | integration |
| US7 | FR-STATE-004, FR-ARCH-001–002, E2E | F009-AC-024 | `f007-f008-f009-e2e` | e2e |

Các fixture access (`source-binding-missing`, `source-auth-denied`,
`source-permission-denied`, `source-temporary-unavailable`, `stable-cursor-missing`,
`batch-checksum-mismatch`, `artifact-checksum-mismatch`) ánh xạ FR-ACCESS/FR-EXTRACT/
FR-CHECKPOINT và catalog lỗi tương ứng; mức test unit/integration/security theo rủi ro.
